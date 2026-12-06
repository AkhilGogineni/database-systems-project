import pymysql
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .auth import login_required
from .db import error_message, execute, query, query_one, transaction
from .utils import optional_int, optional_text, required_text

bp = Blueprint("library", __name__)

PAGE_SIZE = 25
MAX_CUSTOM_EXERCISES = 50


def muscle_groups():
    return query("SELECT muscle_group_id, name FROM MuscleGroup ORDER BY name")


def visible_exercise(exercise_id):
    """A library exercise, or a custom exercise owned by the current user."""
    exercise = query_one(
        "SELECT e.exercise_id, e.name, e.primary_muscle_group_id, mg.name AS primary_muscle, e.equipment, "
        "       c.user_id AS created_by_user, c.created_at "
        "FROM Exercise e "
        "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
        "LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id "
        "WHERE e.exercise_id = %s",
        (exercise_id,))
    if exercise is None or exercise["created_by_user"] not in (None, g.user["user_id"]):
        abort(404)
    return exercise


@bp.route("/exercises")
@login_required
def exercises():
    search = request.args.get("q", "").strip()[:100]
    muscle_id = request.args.get("muscle", type=int)
    equipment = request.args.get("equipment", "").strip() or None
    page = max(request.args.get("page", 1, type=int), 1)

    rows = query(
        "SELECT e.exercise_id, e.name, mg.name AS primary_muscle, e.equipment, "
        "       c.exercise_id IS NOT NULL AS is_custom "
        "FROM Exercise e "
        "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
        "LEFT JOIN CustomExercise c ON c.exercise_id = e.exercise_id "
        "WHERE (c.user_id IS NULL OR c.user_id = %s) "
        "  AND e.name LIKE %s "
        "  AND (%s IS NULL OR e.primary_muscle_group_id = %s) "
        "  AND (%s IS NULL OR e.equipment = %s) "
        "ORDER BY e.name "
        "LIMIT %s OFFSET %s",
        (g.user["user_id"], f"%{search}%", muscle_id, muscle_id, equipment, equipment,
         PAGE_SIZE + 1, (page - 1) * PAGE_SIZE))
    has_next = len(rows) > PAGE_SIZE

    equipment_options = [r["equipment"] for r in query(
        "SELECT DISTINCT equipment FROM Exercise WHERE equipment IS NOT NULL ORDER BY equipment")]
    mine = query(
        "SELECT e.exercise_id, e.name, mg.name AS primary_muscle, e.equipment, c.created_at "
        "FROM CustomExercise c "
        "JOIN Exercise e ON e.exercise_id = c.exercise_id "
        "JOIN MuscleGroup mg ON mg.muscle_group_id = e.primary_muscle_group_id "
        "WHERE c.user_id = %s ORDER BY c.created_at DESC",
        (g.user["user_id"],))

    filters = {"q": search, "muscle": muscle_id or "", "equipment": equipment or ""}
    return render_template("library/list.html", exercises=rows[:PAGE_SIZE], mine=mine,
                           muscles=muscle_groups(), equipment_options=equipment_options,
                           filters=filters, page=page, has_next=has_next)


@bp.route("/exercises/<int:exercise_id>")
@login_required
def detail(exercise_id):
    exercise = visible_exercise(exercise_id)
    secondary = query(
        "SELECT mg.muscle_group_id, mg.name FROM AlsoWorks a "
        "JOIN MuscleGroup mg ON mg.muscle_group_id = a.muscle_group_id "
        "WHERE a.exercise_id = %s ORDER BY mg.name",
        (exercise_id,))
    instructions = query("SELECT instruction FROM ExerciseInstruction WHERE exercise_id = %s "
                         "ORDER BY step_number", (exercise_id,))
    return render_template("library/detail.html", exercise=exercise, secondary=secondary,
                           instructions=instructions)


@bp.route("/exercises/new", methods=["GET", "POST"])
@login_required
def new_exercise():
    muscles = muscle_groups()
    form = request.form
    if request.method == "POST":
        try:
            name = required_text(form.get("name"), "Name", 100)
            equipment = optional_text(form.get("equipment"), "Equipment", 50)
            primary = optional_int(form.get("primary_muscle_group_id"), "Primary muscle")
            if primary is None:
                raise ValueError("Pick a primary muscle group.")
            secondary = [optional_int(v, "Secondary muscle") for v in form.getlist("secondary")]
            steps = [line.strip() for line in form.get("instructions", "").splitlines() if line.strip()]
            if any(len(step) > 255 for step in steps):
                raise ValueError("Each instruction step must be 255 characters or fewer.")
            steps = list(dict.fromkeys(steps))
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template("library/new.html", muscles=muscles, form=form)

        count = query_one("SELECT COUNT(*) AS n FROM CustomExercise WHERE user_id = %s",
                          (g.user["user_id"],))["n"]
        if count >= MAX_CUSTOM_EXERCISES:
            flash(f"You can have at most {MAX_CUSTOM_EXERCISES} custom exercises.", "error")
            return render_template("library/new.html", muscles=muscles, form=form)

        try:
            with transaction():
                cur = execute("INSERT INTO Exercise (primary_muscle_group_id, name, equipment) "
                              "VALUES (%s, %s, %s)", (primary, name, equipment))
                exercise_id = cur.lastrowid
                execute("INSERT INTO CustomExercise (exercise_id, user_id) VALUES (%s, %s)",
                        (exercise_id, g.user["user_id"]))
                # trg_alsoworks_not_primary rejects a secondary muscle equal to the primary one
                for muscle_id in set(secondary):
                    execute("INSERT INTO AlsoWorks (exercise_id, muscle_group_id) VALUES (%s, %s)",
                            (exercise_id, muscle_id))
                for number, step in enumerate(steps, start=1):
                    execute("INSERT INTO ExerciseInstruction (exercise_id, instruction, step_number) "
                            "VALUES (%s, %s, %s)", (exercise_id, step, number))
        except pymysql.MySQLError as exc:
            flash(error_message(exc), "error")
            return render_template("library/new.html", muscles=muscles, form=form)
        flash(f"Created {name}.", "success")
        return redirect(url_for("library.detail", exercise_id=exercise_id))
    return render_template("library/new.html", muscles=muscles, form=form)


@bp.route("/exercises/<int:exercise_id>/delete", methods=["POST"])
@login_required
def delete(exercise_id):
    try:
        cur = execute(
            "DELETE FROM Exercise WHERE exercise_id = %s "
            "AND exercise_id IN (SELECT exercise_id FROM CustomExercise WHERE user_id = %s)",
            (exercise_id, g.user["user_id"]))
    except pymysql.MySQLError as exc:
        if exc.args and exc.args[0] == 1451:
            flash("This exercise is in workouts you've logged, so it can't be deleted.", "error")
        else:
            flash(error_message(exc), "error")
        return redirect(url_for("library.detail", exercise_id=exercise_id))
    if cur.rowcount == 0:
        abort(404)
    flash("Custom exercise deleted.", "success")
    return redirect(url_for("library.exercises"))
