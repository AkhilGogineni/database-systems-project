import pymysql
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import error_message, execute, query, query_one, transaction
from .utils import optional_int, optional_text, required_text

bp = Blueprint("routines", __name__)


def owned_routine(routine_id, for_update=False):
    sql = "SELECT routine_id, name, notes FROM Routine WHERE routine_id = %s AND user_id = %s"
    if for_update:
        sql += " FOR UPDATE"
    routine = query_one(sql, (routine_id, g.user["user_id"]))
    if routine is None:
        abort(404)
    return routine


def read_routine_form(form):
    return (required_text(form.get("name"), "Name", 100),
            optional_text(form.get("notes"), "Notes", 2000))


@bp.route("/routines")
@login_required
def list_routines():
    routines = query(
        "SELECT r.routine_id, r.name, r.notes, "
        "  (SELECT COUNT(*) FROM Has h WHERE h.routine_id = r.routine_id) AS exercise_count, "
        "  (SELECT COUNT(*) FROM Workout w WHERE w.routine_id = r.routine_id) AS times_performed, "
        "  (SELECT MAX(w.start_time) FROM Workout w WHERE w.routine_id = r.routine_id) AS last_performed "
        "FROM Routine r WHERE r.user_id = %s ORDER BY r.name",
        (g.user["user_id"],))
    return render_template("routines/list.html", routines=routines)


@bp.route("/routines/new", methods=["GET", "POST"])
@login_required
def new_routine():
    if request.method == "POST":
        try:
            name, notes = read_routine_form(request.form)
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("routines/new.html", form=request.form)
        cur = execute("INSERT INTO Routine (user_id, name, notes) VALUES (%s, %s, %s)",
                      (g.user["user_id"], name, notes))
        flash("Routine created. Now add some exercises.", "success")
        return redirect(url_for("routines.detail", routine_id=cur.lastrowid))
    return render_template("routines/new.html", form={})


@bp.route("/routines/<int:routine_id>")
@login_required
def detail(routine_id):
    routine = owned_routine(routine_id)
    items = query(
        "SELECT h.position, e.exercise_id, e.name, mg.name AS primary_muscle, h.target_sets, h.target_reps "
        "FROM Has h "
        "JOIN Exercise e ON e.exercise_id = h.exercise_id "
        "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
        "WHERE h.routine_id = %s ORDER BY h.position",
        (routine_id,))
    search = request.args.get("q", "").strip()[:100]
    results = []
    if search:
        results = query(
            "SELECT e.exercise_id, e.name, mg.name AS primary_muscle, e.equipment "
            "FROM Exercise e "
            "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
            "LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id "
            "WHERE (c.user_id IS NULL OR c.user_id = %s) AND e.name LIKE %s "
            "ORDER BY e.name LIMIT 15",
            (g.user["user_id"], f"%{search}%"))
    return render_template("routines/detail.html", routine=routine, items=items,
                           search=search, results=results)


@bp.route("/routines/<int:routine_id>/edit", methods=["POST"])
@login_required
def edit(routine_id):
    owned_routine(routine_id)
    try:
        name, notes = read_routine_form(request.form)
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("routines.detail", routine_id=routine_id))
    execute("UPDATE Routine SET name = %s, notes = %s WHERE routine_id = %s AND user_id = %s",
            (name, notes, routine_id, g.user["user_id"]))
    flash("Routine updated.", "success")
    return redirect(url_for("routines.detail", routine_id=routine_id))


@bp.route("/routines/<int:routine_id>/exercises", methods=["POST"])
@login_required
def add_exercise(routine_id):
    try:
        exercise_id = optional_int(request.form.get("exercise_id"), "Exercise")
        target_sets = optional_int(request.form.get("target_sets"), "Target sets")
        target_reps = optional_int(request.form.get("target_reps"), "Target reps")
        if exercise_id is None:
            raise ValueError("Pick an exercise.")
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("routines.detail", routine_id=routine_id))
    try:
        with transaction():
            owned_routine(routine_id, for_update=True)
            # CHECKs limit the targets; trg_has_custom_exercise_owner blocks other users' custom exercises
            execute("INSERT INTO Has (routine_id, exercise_id, position, target_sets, target_reps) "
                    "SELECT %s, %s, COALESCE(MAX(position), 0) + 1, %s, %s FROM Has WHERE routine_id = %s",
                    (routine_id, exercise_id, target_sets, target_reps, routine_id))
    except pymysql.MySQLError as exc:
        if exc.args and exc.args[0] == 1062:
            flash("That exercise is already in this routine.", "error")
        else:
            flash(error_message(exc), "error")
        return redirect(url_for("routines.detail", routine_id=routine_id))
    flash("Exercise added.", "success")
    return redirect(url_for("routines.detail", routine_id=routine_id))


@bp.route("/routines/<int:routine_id>/exercises/<int:exercise_id>/delete", methods=["POST"])
@login_required
def remove_exercise(routine_id, exercise_id):
    owned_routine(routine_id)
    execute("DELETE FROM Has WHERE routine_id = %s AND exercise_id = %s", (routine_id, exercise_id))
    flash("Exercise removed.", "success")
    return redirect(url_for("routines.detail", routine_id=routine_id))


@bp.route("/routines/<int:routine_id>/delete", methods=["POST"])
@login_required
def delete(routine_id):
    # past workouts keep their data; Workout.routine_id becomes NULL (ON DELETE SET NULL)
    cur = execute("DELETE FROM Routine WHERE routine_id = %s AND user_id = %s",
                  (routine_id, g.user["user_id"]))
    if cur.rowcount == 0:
        abort(404)
    flash("Routine deleted.", "success")
    return redirect(url_for("routines.list_routines"))
