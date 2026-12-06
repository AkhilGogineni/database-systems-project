import functools
import re

import bcrypt
import pymysql
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from .db import error_message, execute, query_one

bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[A-Za-z0-9._]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password):
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def check_password(password, stored_hash):
    return bcrypt.checkpw(password.encode(), stored_hash.encode())


def login_required(view):
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.user is None:
            if request.path.startswith("/api/") or request.is_json:
                return {"error": "Please log in again."}, 401
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)
    return wrapped


def anonymous_only(view):
    @functools.wraps(view)
    def wrapped(**kwargs):
        if g.user is not None:
            return redirect(url_for("history.home"))
        return view(**kwargs)
    return wrapped


@bp.before_app_request
def load_logged_in_user():
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = query_one(
            "SELECT user_id, username, weight_unit FROM `User` WHERE user_id = %s", (user_id,))
        if g.user is None:
            session.clear()


def start_session(user_id, new_account=False):
    session.clear()  # new session id on login prevents session fixation
    session.permanent = True
    session["user_id"] = user_id
    if new_account:
        # the home page greets this session with "Welcome" instead of "Welcome back"
        session["new_account"] = True


def safe_next(target):
    # only allow redirects back into this site, never to another domain
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("history.home")


@bp.route("/register", methods=["GET", "POST"])
@anonymous_only
def register():
    form = request.form
    if request.method == "POST":
        username = form.get("username", "").strip()
        email = form.get("email", "").strip().lower()
        password = form.get("password", "")
        weight_unit = form.get("weight_unit", "lb")
        errors = []
        if not USERNAME_RE.match(username):
            errors.append("Username must be 3-30 letters, numbers, dots, or underscores.")
        if not EMAIL_RE.match(email) or len(email) > 255:
            errors.append("Please enter a valid email address.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters.")
        if password != form.get("confirm", ""):
            errors.append("Passwords don't match.")
        if weight_unit not in ("lb", "kg"):
            errors.append("Choose lb or kg.")

        if not errors:
            taken = query_one(
                "SELECT COUNT(*) AS n FROM `User` WHERE username = %s OR email = %s", (username, email))
            if taken["n"]:
                errors.append("That username or email is already registered.")

        if not errors:
            try:
                cur = execute(
                    "INSERT INTO `User` (username, email, password, first_name, last_name, weight_unit) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (username, email, hash_password(password),
                     form.get("first_name", "").strip()[:50] or None,
                     form.get("last_name", "").strip()[:50] or None,
                     weight_unit))
            except pymysql.MySQLError as exc:
                errors.append(error_message(exc))
            else:
                start_session(cur.lastrowid, new_account=True)
                flash("Welcome to Lite! Start by logging a workout or building a routine.", "success")
                return redirect(url_for("history.home"))

        for message in errors:
            flash(message, "error")
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
@anonymous_only
def login():
    if request.method == "POST":
        login_name = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        user = query_one(
            "SELECT user_id, password FROM `User` WHERE username = %s OR email = %s",
            (login_name, login_name.lower()))
        if user and check_password(password, user["password"]):
            start_session(user["user_id"])
            return redirect(safe_next(request.args.get("next")))
        # same message either way so attackers can't tell which usernames exist
        flash("Incorrect username/email or password.", "error")
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You've been logged out.")
    return redirect(url_for("auth.login"))
