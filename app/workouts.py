import re

import pymysql
from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, url_for

from .auth import login_required
from .db import error_message, execute, query, query_one, transaction
from .utils import optional_float, optional_int, optional_text

bp = Blueprint("workouts", __name__)

SET_TYPES = ("warmup", "normal", "dropset", "failure")
SET_FIELDS = ("weight", "reps", "duration_seconds", "distance", "rpe")
# label, input step, min, max
FIELD_INPUTS = {
    "weight": ("Weight", "0.5", "0", None),
    "reps": ("Reps", "1", "0", None),
    "duration_seconds": ("Time (s)", "1", "0", None),
    "distance": ("Dist (m)", "1", "0", None),
    "rpe": ("RPE", "0.5", "1", "10"),
}
# holds done for time; "Plank Tap Shoulder" and "Push-Up to Side Plank" are rep exercises
TIMED_NAME = re.compile(r"^(?!.* to ).*(plank|hold|wall sit)$|\bl-sit\b")


@bp.app_context_processor
def set_field_inputs():
    return {"field_inputs": FIELD_INPUTS}


def owned_workout(workout_id):
    workout = query_one(
        "SELECT workout_id, user_id, routine_id, title, description, start_time, end_time "
        "FROM Workout WHERE workout_id = %s AND user_id = %s",
        (workout_id, g.user["user_id"]))
    if workout is None:
        abort(404)
    return workout


def measurement_fields(name, muscle, equipment, sets):
    """Which set columns make sense for an exercise (runs: time and distance,
    push-ups: reps and RPE, planks: time and RPE, lifts: weight, reps, RPE)."""
    bodyweight = equipment in ("Body Weight", "Assisted")
    if muscle == "Cardiovascular System":
        fields = {"duration_seconds", "distance"}
    elif TIMED_NAME.search(name.lower()):
        fields = {"duration_seconds", "rpe"} if bodyweight else {"weight", "duration_seconds", "rpe"}
    elif bodyweight:
        fields = {"reps", "rpe"}
    else:
        fields = {"weight", "reps", "rpe"}
    # never hide something the user actually logged
    fields |= {f for s in sets if s["completed"] for f in SET_FIELDS if s[f] is not None}
    return [f for f in SET_FIELDS if f in fields]


def load_exercises(workout_id):
    """Exercises in a workout, each with its sets and the columns to show, in order."""
    rows = query(
        "SELECT we.position, we.exercise_id, e.name, e.equipment, mg.name AS muscle, we.notes, "
        "       s.set_index, s.set_type, s.weight, s.reps, s.distance, s.duration_seconds, s.rpe, s.completed "
        "FROM WorkoutExercise we "
        "JOIN Exercise e ON e.exercise_id = we.exercise_id "
        "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
        "LEFT JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position "
        "WHERE we.workout_id = %s "
        "ORDER BY we.position, s.set_index",
        (workout_id,))
    exercises = []
    for row in rows:
        if not exercises or exercises[-1]["position"] != row["position"]:
            exercises.append({"position": row["position"], "exercise_id": row["exercise_id"],
                              "name": row["name"], "equipment": row["equipment"],
                              "muscle": row["muscle"], "notes": row["notes"], "sets": []})
        if row["set_index"] is not None:
            exercises[-1]["sets"].append(row)
    for ex in exercises:
        ex["fields"] = measurement_fields(ex["name"], ex["muscle"], ex["equipment"], ex["sets"])
    return exercises


def lock_workout(workout_id):
    """Inside a transaction: locks the workout row so two tabs adding
    exercises or sets at the same moment can't pick the same number."""
    row = query_one("SELECT workout_id FROM Workout WHERE workout_id = %s AND user_id = %s FOR UPDATE",
                    (workout_id, g.user["user_id"]))
    if row is None:
        abort(404)


def exercises_partial(workout_id):
    html = render_template("workouts/_exercises.html", workout_id=workout_id,
                           exercises=load_exercises(workout_id), unit=g.user["weight_unit"],
                           set_types=SET_TYPES)
    return jsonify(html=html)


def json_error(message, status=400):
    return jsonify(error=message), status


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
@bp.route("/workouts/start")
@login_required
def start():
    active = query_one(
        "SELECT workout_id, title, start_time FROM Workout "
        "WHERE user_id = %s AND end_time IS NULL ORDER BY start_time DESC LIMIT 1",
        (g.user["user_id"],))
    routines = query(
        "SELECT r.routine_id, r.name, COUNT(h.exercise_id) AS exercise_count "
        "FROM Routine r LEFT JOIN Has h ON h.routine_id = r.routine_id "
        "WHERE r.user_id = %s GROUP BY r.routine_id, r.name ORDER BY r.name",
        (g.user["user_id"],))
    return render_template("workouts/start.html", active=active, routines=routines)


@bp.route("/workouts/start-empty", methods=["POST"])
@login_required
def start_empty():
    try:
        title = optional_text(request.form.get("title"), "Title", 100) or "Workout"
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("workouts.start"))
    cur = execute("INSERT INTO Workout (user_id, title, start_time) VALUES (%s, %s, NOW())",
                  (g.user["user_id"], title))
    return redirect(url_for("workouts.log", workout_id=cur.lastrowid))


@bp.route("/workouts/start-routine/<int:routine_id>", methods=["POST"])
@login_required
def start_from_routine(routine_id):
    try:
        execute("CALL start_workout_from_routine(%s, %s, @new_workout_id)",
                (g.user["user_id"], routine_id))
    except pymysql.MySQLError as exc:
        flash(error_message(exc), "error")
        return redirect(url_for("workouts.start"))
    new_id = query_one("SELECT @new_workout_id AS workout_id")["workout_id"]
    return redirect(url_for("workouts.log", workout_id=new_id))


@bp.route("/workouts/<int:workout_id>")
@login_required
def log(workout_id):
    workout = owned_workout(workout_id)
    return render_template("workouts/log.html", workout=workout, workout_id=workout_id,
                           exercises=load_exercises(workout_id), unit=g.user["weight_unit"],
                           set_types=SET_TYPES)


@bp.route("/workouts/<int:workout_id>/finish", methods=["POST"])
@login_required
def finish(workout_id):
    owned_workout(workout_id)
    try:
        description = optional_text(request.form.get("description"), "Notes", 2000)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("workouts.log", workout_id=workout_id))
    execute("UPDATE Workout SET end_time = COALESCE(end_time, NOW()), "
            "description = COALESCE(%s, description) "
            "WHERE workout_id = %s AND user_id = %s",
            (description, workout_id, g.user["user_id"]))
    flash("Workout saved. Nice work!", "success")
    return redirect(url_for("history.detail", workout_id=workout_id))


# ---------------------------------------------------------------------------
# JSON endpoints used by static/workout.js (page updates without reloading)
# ---------------------------------------------------------------------------
@bp.route("/api/exercises/search")
@login_required
def search_exercises():
    term = request.args.get("q", "").strip()
    if len(term) < 2:
        return jsonify(results=[])
    rows = query(
        "SELECT e.exercise_id, e.name, mg.name AS primary_muscle, e.equipment "
        "FROM Exercise e "
        "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
        "LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id "
        "WHERE (c.user_id IS NULL OR c.user_id = %s) AND e.name LIKE %s "
        "ORDER BY e.name LIMIT 20",
        (g.user["user_id"], f"%{term}%"))
    return jsonify(results=rows)


@bp.route("/api/workouts/<int:workout_id>/exercises", methods=["POST"])
@login_required
def add_exercise(workout_id):
    exercise_id = (request.get_json(silent=True) or {}).get("exercise_id")
    if not isinstance(exercise_id, int):
        return json_error("Pick an exercise to add.")
    try:
        with transaction():
            lock_workout(workout_id)
            position = query_one(
                "SELECT COALESCE(MAX(position), 0) + 1 AS next FROM WorkoutExercise WHERE workout_id = %s",
                (workout_id,))["next"]
            # trg_we_custom_exercise_owner_ins rejects another user's custom exercise
            execute("INSERT INTO WorkoutExercise (workout_id, position, exercise_id) VALUES (%s, %s, %s)",
                    (workout_id, position, exercise_id))
            execute("INSERT INTO `Set` (workout_id, position, set_index, set_type, completed) "
                    "VALUES (%s, %s, 1, 'normal', FALSE)", (workout_id, position))
    except pymysql.MySQLError as exc:
        return json_error(error_message(exc))
    return exercises_partial(workout_id)


@bp.route("/api/workouts/<int:workout_id>/exercises/<int:position>/sets", methods=["POST"])
@login_required
def add_set(workout_id, position):
    try:
        with transaction():
            lock_workout(workout_id)
            if query_one("SELECT position FROM WorkoutExercise WHERE workout_id = %s AND position = %s",
                         (workout_id, position)) is None:
                abort(404)
            # new set starts with the same numbers as the previous one
            last = query_one(
                "SELECT set_index, weight, reps, distance, duration_seconds FROM `Set` "
                "WHERE workout_id = %s AND position = %s ORDER BY set_index DESC LIMIT 1",
                (workout_id, position)) or {"set_index": 0, "weight": None, "reps": None,
                                            "distance": None, "duration_seconds": None}
            execute(
                "INSERT INTO `Set` (workout_id, position, set_index, set_type, weight, reps, "
                "                   distance, duration_seconds, completed) "
                "VALUES (%s, %s, %s, 'normal', %s, %s, %s, %s, FALSE)",
                (workout_id, position, last["set_index"] + 1, last["weight"], last["reps"],
                 last["distance"], last["duration_seconds"]))
    except pymysql.MySQLError as exc:
        return json_error(error_message(exc))
    return exercises_partial(workout_id)


@bp.route("/api/workouts/<int:workout_id>/sets/<int:position>/<int:set_index>", methods=["POST"])
@login_required
def update_set(workout_id, position, set_index):
    owned_workout(workout_id)
    data = request.get_json(silent=True) or {}
    try:
        set_type = data.get("set_type", "normal")
        if set_type not in SET_TYPES:
            raise ValueError("Pick a valid set type.")
        values = (
            set_type,
            optional_float(data.get("weight"), "Weight"),
            optional_int(data.get("reps"), "Reps"),
            optional_float(data.get("distance"), "Distance"),
            optional_int(data.get("duration_seconds"), "Time"),
            optional_float(data.get("rpe"), "RPE"),
            bool(data.get("completed")),
        )
    except ValueError as exc:
        return json_error(str(exc))
    try:
        # CHECK constraints (chk_set_*) reject negative or out-of-range values
        execute("UPDATE `Set` SET set_type = %s, weight = %s, reps = %s, distance = %s, "
                "duration_seconds = %s, rpe = %s, completed = %s "
                "WHERE workout_id = %s AND position = %s AND set_index = %s",
                values + (workout_id, position, set_index))
    except pymysql.MySQLError as exc:
        return json_error(error_message(exc))
    return jsonify(ok=True)


@bp.route("/api/workouts/<int:workout_id>/sets/<int:position>/<int:set_index>/delete", methods=["POST"])
@login_required
def delete_set(workout_id, position, set_index):
    owned_workout(workout_id)
    execute("DELETE FROM `Set` WHERE workout_id = %s AND position = %s AND set_index = %s",
            (workout_id, position, set_index))
    return exercises_partial(workout_id)


@bp.route("/api/workouts/<int:workout_id>/exercises/<int:position>/delete", methods=["POST"])
@login_required
def delete_exercise(workout_id, position):
    owned_workout(workout_id)
    # its sets are removed by ON DELETE CASCADE
    execute("DELETE FROM WorkoutExercise WHERE workout_id = %s AND position = %s",
            (workout_id, position))
    return exercises_partial(workout_id)
