import pymysql
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from .auth import check_password, login_required
from .db import error_message, execute, query_one, transaction
from .utils import optional_text

bp = Blueprint("profile", __name__)

LB_PER_KG = 2.20462


def load_profile():
    return query_one(
        "SELECT u.username, u.email, u.first_name, u.last_name, u.phone, u.weight_unit, u.created_at, "
        "  (SELECT COUNT(*) FROM Workout w WHERE w.user_id = u.user_id AND w.end_time IS NOT NULL) AS total_workouts, "
        "  (SELECT MAX(w.start_time) FROM Workout w WHERE w.user_id = u.user_id) AS last_workout "
        "FROM `User` u WHERE u.user_id = %s",
        (g.user["user_id"],))


@bp.route("/profile")
@login_required
def view():
    return render_template("profile/view.html", profile=load_profile())


@bp.route("/profile/edit", methods=["POST"])
@login_required
def edit():
    form = request.form
    try:
        first_name = optional_text(form.get("first_name"), "First name", 50)
        last_name = optional_text(form.get("last_name"), "Last name", 50)
        phone = optional_text(form.get("phone"), "Phone", 20)
        weight_unit = form.get("weight_unit")
        if weight_unit not in ("lb", "kg"):
            raise ValueError("Weight unit must be lb or kg.")
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("profile.view"))
    try:
        with transaction():
            execute("UPDATE `User` SET first_name = %s, last_name = %s, phone = %s, weight_unit = %s "
                    "WHERE user_id = %s",
                    (first_name, last_name, phone, weight_unit, g.user["user_id"]))
            # weights are stored in the user's unit, so convert them when the unit changes
            if weight_unit != g.user["weight_unit"]:
                factor = LB_PER_KG if weight_unit == "lb" else 1 / LB_PER_KG
                execute("UPDATE `Set` s JOIN Workout w ON w.workout_id = s.workout_id "
                        "SET s.weight = ROUND(s.weight * %s, 2) "
                        "WHERE w.user_id = %s AND s.weight IS NOT NULL",
                        (factor, g.user["user_id"]))
    except pymysql.MySQLError as exc:
        flash(error_message(exc), "error")
        return redirect(url_for("profile.view"))
    flash("Profile updated.", "success")
    return redirect(url_for("profile.view"))


@bp.route("/profile/delete", methods=["POST"])
@login_required
def delete_account():
    row = query_one("SELECT password FROM `User` WHERE user_id = %s", (g.user["user_id"],))
    if not check_password(request.form.get("password", ""), row["password"]):
        flash("Password is incorrect. Your account was not deleted.", "error")
        return redirect(url_for("profile.view"))
    # the app account has no DELETE on `User`; the procedure removes everything the user owns
    execute("CALL delete_user_account(%s)", (g.user["user_id"],))
    session.clear()
    flash("Your account and all of your data were deleted.", "success")
    return redirect(url_for("auth.login"))
