import pymysql
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import error_message, execute, query, query_one
from .library import visible_exercise
from .utils import optional_int, optional_text, parse_date, parse_datetime_local
from .workouts import load_exercises, owned_workout

bp = Blueprint("history", __name__)

PAGE_SIZE = 20
# ORDER BY can't take a placeholder, so only these exact clauses are allowed
SORTS = {"newest": "w.start_time DESC", "oldest": "w.start_time ASC"}

HISTORY_SQL = (
    "SELECT w.workout_id, w.title, w.start_time, w.end_time, "
    "       TIMESTAMPDIFF(MINUTE, w.start_time, w.end_time) AS duration_minutes, "
    "       COUNT(DISTINCT we.position) AS exercises, "
    "       COALESCE(SUM(s.completed), 0) AS sets_completed, "
    "       COALESCE(SUM(CASE WHEN s.completed AND s.set_type <> 'warmup' "
    "                THEN COALESCE(s.weight, 0) * COALESCE(s.reps, 0) ELSE 0 END), 0) AS total_volume "
    "FROM Workout w "
    "LEFT JOIN WorkoutExercise we ON we.workout_id = w.workout_id "
    "LEFT JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position "
    "WHERE w.user_id = %s "
    "  AND (%s IS NULL OR w.start_time >= %s) "
    "  AND (%s IS NULL OR w.start_time < DATE_ADD(%s, INTERVAL 1 DAY)) "
    "GROUP BY w.workout_id, w.title, w.start_time, w.end_time "
)


@bp.route("/")
@login_required
def home():
    uid = g.user["user_id"]
    active = query_one(
        "SELECT workout_id, title, start_time, TIMESTAMPDIFF(MINUTE, start_time, NOW()) AS minutes_elapsed "
        "FROM Workout WHERE user_id = %s AND end_time IS NULL ORDER BY start_time DESC LIMIT 1",
        (uid,))
    recent = query(HISTORY_SQL + "ORDER BY w.start_time DESC LIMIT 5", (uid, None, None, None, None))
    return render_template("history/home.html", active=active, recent=recent)


@bp.route("/history")
@login_required
def history():
    start = parse_date(request.args.get("from"))
    end = parse_date(request.args.get("to"))
    sort = request.args.get("sort", "newest")
    if sort not in SORTS:
        sort = "newest"
    page = max(request.args.get("page", 1, type=int), 1)
    rows = query(HISTORY_SQL + f"ORDER BY {SORTS[sort]} LIMIT %s OFFSET %s",
                 (g.user["user_id"], start, start, end, end, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE))
    filters = {"from": start.isoformat() if start else "", "to": end.isoformat() if end else "", "sort": sort}
    return render_template("history/list.html", workouts=rows[:PAGE_SIZE], filters=filters,
                           page=page, has_next=len(rows) > PAGE_SIZE)


@bp.route("/history/<int:workout_id>")
@login_required
def detail(workout_id):
    workout = owned_workout(workout_id)
    exercises = load_exercises(workout_id)
    swap = request.args.get("swap", type=int)
    search = request.args.get("q", "").strip()[:100]
    results = []
    if swap and search:
        results = query(
            "SELECT e.exercise_id, e.name, mg.name AS primary_muscle FROM Exercise e "
            "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
            "LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id "
            "WHERE (c.user_id IS NULL OR c.user_id = %s) AND e.name LIKE %s ORDER BY e.name LIMIT 15",
            (g.user["user_id"], f"%{search}%"))
    volume = sum((s["weight"] or 0) * (s["reps"] or 0)
                 for ex in exercises for s in ex["sets"] if s["completed"] and s["set_type"] != "warmup")
    return render_template("history/detail.html", workout=workout, exercises=exercises, volume=volume,
                           unit=g.user["weight_unit"], swap=swap, search=search, results=results)


@bp.route("/history/<int:workout_id>/edit", methods=["POST"])
@login_required
def edit(workout_id):
    owned_workout(workout_id)
    try:
        title = optional_text(request.form.get("title"), "Title", 100)
        start = parse_datetime_local(request.form.get("start_time"), "Start")
        end = parse_datetime_local(request.form.get("end_time"), "End")
        if start is None:
            raise ValueError("Start time is required.")
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("history.detail", workout_id=workout_id))
    try:
        # chk_workout_times rejects an end time before the start time
        execute("UPDATE Workout SET title = %s, start_time = %s, end_time = %s "
                "WHERE workout_id = %s AND user_id = %s",
                (title, start, end, workout_id, g.user["user_id"]))
    except pymysql.MySQLError as exc:
        flash(error_message(exc), "error")
        return redirect(url_for("history.detail", workout_id=workout_id))
    flash("Workout updated.", "success")
    return redirect(url_for("history.detail", workout_id=workout_id))


@bp.route("/history/<int:workout_id>/exercises/<int:position>/swap", methods=["POST"])
@login_required
def swap_exercise(workout_id, position):
    owned_workout(workout_id)
    try:
        exercise_id = optional_int(request.form.get("exercise_id"), "Exercise")
        # trg_we_custom_exercise_owner_upd rejects another user's custom exercise
        execute("UPDATE WorkoutExercise SET exercise_id = %s WHERE workout_id = %s AND position = %s",
                (exercise_id, workout_id, position))
    except (ValueError, pymysql.MySQLError) as exc:
        flash(str(exc) if isinstance(exc, ValueError) else error_message(exc), "error")
        return redirect(url_for("history.detail", workout_id=workout_id))
    flash("Exercise changed.", "success")
    return redirect(url_for("history.detail", workout_id=workout_id))


@bp.route("/history/<int:workout_id>/delete", methods=["POST"])
@login_required
def delete(workout_id):
    owned_workout(workout_id)
    # its exercises and sets are removed by ON DELETE CASCADE
    execute("DELETE FROM Workout WHERE workout_id = %s AND user_id = %s",
            (workout_id, g.user["user_id"]))
    flash("Workout deleted.", "success")
    return redirect(url_for("history.history"))


@bp.route("/progress")
@login_required
def progress():
    exercises = query(
        "SELECT e.exercise_id, e.name, COUNT(DISTINCT w.workout_id) AS times_performed, "
        "       MAX(w.start_time) AS last_performed "
        "FROM Workout w "
        "JOIN WorkoutExercise we ON we.workout_id = w.workout_id "
        "JOIN Exercise e ON e.exercise_id = we.exercise_id "
        "WHERE w.user_id = %s "
        "GROUP BY e.exercise_id, e.name ORDER BY times_performed DESC, e.name",
        (g.user["user_id"],))
    return render_template("history/progress.html", exercises=exercises)


@bp.route("/progress/<int:exercise_id>")
@login_required
def exercise_history(exercise_id):
    exercise = visible_exercise(exercise_id)
    rows = query(
        "SELECT w.workout_id, DATE(w.start_time) AS workout_date, MAX(s.weight) AS top_weight, "
        "       ROUND(MAX(s.weight * (1 + s.reps / 30)), 1) AS est_one_rep_max, "
        "       SUM(s.weight * s.reps) AS volume, COUNT(*) AS working_sets "
        "FROM Workout w "
        "JOIN WorkoutExercise we ON we.workout_id = w.workout_id "
        "JOIN `Set` s ON s.workout_id = we.workout_id AND s.position = we.position "
        "WHERE w.user_id = %s AND we.exercise_id = %s AND s.completed = TRUE AND s.set_type <> 'warmup' "
        "GROUP BY w.workout_id, w.start_time ORDER BY w.start_time DESC",
        (g.user["user_id"], exercise_id))
    return render_template("history/exercise.html", exercise=exercise, rows=rows,
                           unit=g.user["weight_unit"])
