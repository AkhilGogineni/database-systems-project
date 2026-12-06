from datetime import datetime

import pymysql
from flask import Blueprint, Response, flash, g, redirect, render_template, request, url_for

from . import hevy
from .auth import login_required
from .db import error_message, execute, query, query_one, transaction
from .utils import parse_date

bp = Blueprint("csv_io", __name__)

MAX_ROWS = 20000


class ImportProblem(Exception):
    pass


@bp.route("/data")
@login_required
def data_page():
    return render_template("csv/data.html", columns=hevy.COLUMNS)


@bp.route("/data/export")
@login_required
def export():
    """Finished workouts as a Hevy-format CSV (completed sets only, like Hevy)."""
    start = parse_date(request.args.get("from"))
    end = parse_date(request.args.get("to"))
    rows = query(
        "SELECT w.title, w.description, w.start_time, w.end_time, e.name AS exercise, "
        "       we.notes, we.superset_id, s.set_index, s.set_type, s.weight, s.reps, "
        "       s.distance, s.duration_seconds, s.rpe "
        "FROM Workout w "
        "JOIN WorkoutExercise we ON we.workout_id = w.workout_id "
        "JOIN Exercise e ON e.exercise_id = we.exercise_id "
        "JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position "
        "WHERE w.user_id = %s AND w.end_time IS NOT NULL AND s.completed = TRUE "
        "  AND (%s IS NULL OR w.start_time >= %s) "
        "  AND (%s IS NULL OR w.start_time < DATE_ADD(%s, INTERVAL 1 DAY)) "
        "ORDER BY w.start_time DESC, w.workout_id, we.position, s.set_index",
        (g.user["user_id"], start, start, end, end))
    filename = f"workout_data_{datetime.now():%Y%m%d}.csv"
    return Response(hevy.write_csv(rows, g.user["weight_unit"]), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


def find_exercise(name, cache, created):
    """Library or own custom exercise with this name (or its Hevy alias).
    Unknown names become a new custom exercise for this user."""
    if name in cache:
        return cache[name]
    for candidate in (name, hevy.LIBRARY_NAMES.get(name)):
        if candidate is None:
            continue
        row = query_one(
            "SELECT e.exercise_id FROM Exercise e "
            "LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id "
            "WHERE e.name = %s AND (c.user_id IS NULL OR c.user_id = %s) "
            "ORDER BY c.user_id IS NULL, e.exercise_id LIMIT 1",
            (candidate, g.user["user_id"]))
        if row:
            cache[name] = row["exercise_id"]
            return cache[name]
    exercise_id = execute(
        "INSERT INTO Exercise (primary_muscle_group_id, name, equipment) "
        "SELECT muscle_group_id, %s, %s FROM MuscleGroup WHERE name = %s",
        (name, hevy.guess_equipment(name), hevy.guess_muscle(name))).lastrowid
    execute("INSERT INTO CustomExercise (exercise_id, user_id) VALUES (%s, %s)",
            (exercise_id, g.user["user_id"]))
    created.append(name)
    cache[name] = exercise_id
    return exercise_id


def save_workouts(workouts):
    """Inserts everything in one transaction. Returns (imported, skipped, new exercise names)."""
    imported = skipped = 0
    cache, created = {}, []
    unit = g.user["weight_unit"]
    with transaction():
        # Lock this user's row so two imports at once (a double-click or refresh) run one after
        # the other; otherwise both pass the duplicate check before either has saved anything.
        query_one("SELECT user_id FROM `User` WHERE user_id = %s FOR UPDATE", (g.user["user_id"],))
        for workout in workouts:
            label = f"Workout starting {workout['start']:%Y-%m-%d %H:%M}"
            duplicate = query_one(
                "SELECT workout_id FROM Workout WHERE user_id = %s AND start_time = %s AND title <=> %s",
                (g.user["user_id"], workout["start"], workout["title"]))
            if duplicate:
                skipped += 1
                continue
            try:
                # chk_workout_times rejects an end before the start
                workout_id = execute(
                    "INSERT INTO Workout (user_id, title, description, start_time, end_time) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (g.user["user_id"], workout["title"], workout["description"],
                     workout["start"], workout["end"] or workout["start"])).lastrowid
                for position, exercise in enumerate(workout["exercises"], start=1):
                    execute("INSERT INTO WorkoutExercise (workout_id, position, exercise_id, notes, superset_id) "
                            "VALUES (%s, %s, %s, %s, %s)",
                            (workout_id, position, find_exercise(exercise["name"], cache, created),
                             exercise["notes"], exercise["superset"]))
                    for set_index, s in enumerate(exercise["sets"], start=1):
                        # CHECK constraints reject negative values, bad set types, RPE outside 1-10, etc.
                        execute("INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, "
                                "distance, duration_seconds, rpe, completed) "
                                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)",
                                (workout_id, position, set_index, s["set_type"],
                                 hevy.weight_from_lbs(s["weight_lbs"], unit), s["reps"], s["distance_m"],
                                 s["duration_seconds"], s["rpe"]))
            except pymysql.MySQLError as exc:
                raise ImportProblem(f"{label}: {error_message(exc)}")
            imported += 1
    return imported, skipped, created


@bp.route("/data/import", methods=["POST"])
@login_required
def import_csv():
    upload = request.files.get("file")
    if not upload or not upload.filename:
        flash("Choose a CSV file to import.", "error")
        return redirect(url_for("csv_io.data_page"))
    try:
        try:
            text = upload.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ImportProblem("The file must be a UTF-8 CSV file.")
        workouts = hevy.read_csv(text, MAX_ROWS)
        imported, skipped, created = save_workouts(workouts)
    except (ImportProblem, hevy.HevyError) as exc:
        flash(f"Nothing was imported. {exc}", "error")
        return redirect(url_for("csv_io.data_page"))
    message = f"Imported {imported} workout{'s' if imported != 1 else ''}."
    if skipped:
        message += f" Skipped {skipped} already in your history."
    if created:
        message += f" Added {len(created)} custom exercise{'s' if len(created) != 1 else ''} " \
                   f"not in the library: {', '.join(created[:6])}{'…' if len(created) > 6 else ''}."
    flash(message, "success")
    return redirect(url_for("history.history"))
