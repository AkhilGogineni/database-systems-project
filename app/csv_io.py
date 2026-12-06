import csv
import io
from datetime import datetime

import pymysql
from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import error_message, execute, query, query_one, transaction
from .utils import optional_float, optional_int, parse_date

bp = Blueprint("csv_io", __name__)

COLUMNS = ["workout_start", "workout_end", "workout_title", "exercise_order", "exercise",
           "set_number", "set_type", "weight", "weight_unit", "reps", "distance_m",
           "duration_seconds", "rpe", "completed"]
SET_TYPES = ("warmup", "normal", "dropset", "failure")
MAX_ROWS = 5000
LB_PER_KG = 2.20462
FORMULA_CHARS = ("=", "+", "-", "@")


class ImportProblem(Exception):
    pass


def csv_safe(value):
    """Stops spreadsheet apps from running a cell as a formula."""
    if isinstance(value, str) and value.startswith(FORMULA_CHARS):
        return "'" + value
    return value


def csv_text(value):
    value = (value or "").strip()
    if value.startswith("'") and value[1:2] in FORMULA_CHARS:
        value = value[1:]
    return value


def parse_csv_datetime(value, field):
    value = csv_text(value)
    if not value:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    raise ValueError(f"{field} must look like 2026-09-15 18:00.")


def parse_completed(value):
    value = csv_text(value).lower()
    if value in ("1", "true", "yes", "y"):
        return True
    if value in ("", "0", "false", "no", "n"):
        return False
    raise ValueError("completed must be true or false.")


@bp.route("/data")
@login_required
def data_page():
    return render_template("csv/data.html", columns=COLUMNS)


@bp.route("/data/export")
@login_required
def export():
    start = parse_date(request.args.get("from"))
    end = parse_date(request.args.get("to"))
    rows = query(
        "SELECT DATE_FORMAT(w.start_time, '%%Y-%%m-%%d %%H:%%i') AS workout_start, "
        "       DATE_FORMAT(w.end_time, '%%Y-%%m-%%d %%H:%%i') AS workout_end, "
        "       w.title AS workout_title, we.position AS exercise_order, e.name AS exercise, "
        "       s.set_index AS set_number, s.set_type, s.weight, u.weight_unit, s.reps, "
        "       s.distance AS distance_m, s.duration_seconds, s.rpe, s.completed "
        "FROM Workout w "
        "JOIN `User` u ON u.user_id = w.user_id "
        "JOIN WorkoutExercise we ON we.workout_id = w.workout_id "
        "JOIN Exercise e ON e.exercise_id = we.exercise_id "
        "JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position "
        "WHERE w.user_id = %s AND w.end_time IS NOT NULL "
        "  AND (%s IS NULL OR w.start_time >= %s) "
        "  AND (%s IS NULL OR w.start_time < DATE_ADD(%s, INTERVAL 1 DAY)) "
        "ORDER BY w.start_time, we.position, s.set_index",
        (g.user["user_id"], start, start, end, end))

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for row in rows:
        row["completed"] = "true" if row["completed"] else "false"
        writer.writerow([csv_safe(row[c]) if row[c] is not None else "" for c in COLUMNS])
    filename = f"lite_workouts_{datetime.now():%Y%m%d}.csv"
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def read_rows(upload):
    try:
        text = upload.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ImportProblem("The file must be a UTF-8 CSV file.")
    reader = csv.DictReader(io.StringIO(text))
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise ImportProblem("The CSV is missing these columns: " + ", ".join(missing))
    rows = list(reader)
    if not rows:
        raise ImportProblem("The CSV has no data rows.")
    if len(rows) > MAX_ROWS:
        raise ImportProblem(f"Please import at most {MAX_ROWS} rows at a time.")
    return rows


def find_exercise(name, cache):
    if name not in cache:
        row = query_one(
            "SELECT e.exercise_id FROM Exercise e "
            "LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id "
            "WHERE e.name = %s AND (c.user_id IS NULL OR c.user_id = %s) "
            "ORDER BY c.user_id IS NULL, e.exercise_id LIMIT 1",
            (name, g.user["user_id"]))
        cache[name] = row["exercise_id"] if row else None
    return cache[name]


def parse_workouts(rows):
    """Checks every row and groups them into workouts.
    Raises ImportProblem listing the bad rows; nothing is saved in that case."""
    unit = g.user["weight_unit"]
    workouts = {}
    errors = []
    exercise_cache = {}
    for line, raw in enumerate(rows, start=2):  # line 1 is the header
        try:
            start = parse_csv_datetime(raw["workout_start"], "workout_start")
            if start is None:
                raise ValueError("workout_start is required.")
            end = parse_csv_datetime(raw["workout_end"], "workout_end")
            title = csv_text(raw["workout_title"])[:100] or None
            order = optional_int(csv_text(raw["exercise_order"]), "exercise_order")
            set_number = optional_int(csv_text(raw["set_number"]), "set_number")
            if order is None or set_number is None:
                raise ValueError("exercise_order and set_number are required.")
            name = csv_text(raw["exercise"])
            exercise_id = find_exercise(name, exercise_cache)
            if exercise_id is None:
                raise ValueError(f'unknown exercise "{name}".')
            set_type = csv_text(raw["set_type"]).lower() or "normal"
            weight = optional_float(csv_text(raw["weight"]), "weight")
            row_unit = csv_text(raw["weight_unit"]).lower() or unit
            if row_unit not in ("lb", "kg"):
                raise ValueError("weight_unit must be lb or kg.")
            if weight is not None and row_unit != unit:
                weight = round(weight * (LB_PER_KG if unit == "lb" else 1 / LB_PER_KG), 2)
            set_row = (set_number, set_type, weight,
                       optional_int(csv_text(raw["reps"]), "reps"),
                       optional_float(csv_text(raw["distance_m"]), "distance_m"),
                       optional_int(csv_text(raw["duration_seconds"]), "duration_seconds"),
                       optional_float(csv_text(raw["rpe"]), "rpe"),
                       parse_completed(raw["completed"]))
        except ValueError as exc:
            errors.append(f"Row {line}: {exc}")
            continue

        workout = workouts.setdefault((start, title), {"end": end, "exercises": {}})
        exercise = workout["exercises"].setdefault(order, {"exercise_id": exercise_id, "sets": {}})
        if exercise["exercise_id"] != exercise_id:
            errors.append(f"Row {line}: exercise_order {order} is used for two different exercises.")
        elif set_number in exercise["sets"]:
            errors.append(f"Row {line}: set {set_number} of exercise {order} appears twice.")
        else:
            exercise["sets"][set_number] = (line, set_row)
    if errors:
        raise ImportProblem("; ".join(errors[:8]) + (f" (and {len(errors) - 8} more)" if len(errors) > 8 else ""))
    return workouts


def save_workouts(workouts):
    """Inserts all workouts in one transaction. Returns (imported, skipped)."""
    imported = skipped = 0
    with transaction():
        for (start, title), workout in workouts.items():
            duplicate = query_one(
                "SELECT workout_id FROM Workout WHERE user_id = %s AND start_time = %s AND title <=> %s",
                (g.user["user_id"], start, title))
            if duplicate:
                skipped += 1
                continue
            try:
                # chk_workout_times rejects an end before the start
                workout_id = execute(
                    "INSERT INTO Workout (user_id, title, start_time, end_time) VALUES (%s, %s, %s, %s)",
                    (g.user["user_id"], title, start, workout["end"] or start)).lastrowid
            except pymysql.MySQLError as exc:
                raise ImportProblem(f"Workout starting {start:%Y-%m-%d %H:%M}: {error_message(exc)}")
            for position, (order, exercise) in enumerate(sorted(workout["exercises"].items()), start=1):
                execute("INSERT INTO WorkoutExercise (workout_id, position, exercise_id) VALUES (%s, %s, %s)",
                        (workout_id, position, exercise["exercise_id"]))
                for set_index, (_, (line, values)) in enumerate(sorted(exercise["sets"].items()), start=1):
                    try:
                        # CHECK constraints reject negative values, bad set types, RPE outside 1-10, etc.
                        execute("INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, "
                                "distance, duration_seconds, rpe, completed) "
                                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                                (workout_id, position, set_index) + values[1:])
                    except pymysql.MySQLError as exc:
                        raise ImportProblem(f"Row {line}: {error_message(exc)}")
            imported += 1
    return imported, skipped


@bp.route("/data/import", methods=["POST"])
@login_required
def import_csv():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        flash("Choose a CSV file to import.", "error")
        return redirect(url_for("csv_io.data_page"))
    try:
        imported, skipped = save_workouts(parse_workouts(read_rows(upload)))
    except ImportProblem as exc:
        flash(f"Nothing was imported. {exc}", "error")
        return redirect(url_for("csv_io.data_page"))
    message = f"Imported {imported} workout{'s' if imported != 1 else ''}."
    if skipped:
        message += f" Skipped {skipped} already in your history."
    flash(message, "success")
    return redirect(url_for("history.history"))
