"""Database access. Every statement is hand-written SQL with %s placeholders,
so user input is always sent as data and never pasted into the SQL text."""
from contextlib import contextmanager

import pymysql
from flask import current_app, g

# Friendly messages for the CHECK constraints in sql/01_schema.sql
CHECK_MESSAGES = {
    "chk_user_weight_unit": "Weight unit must be lb or kg.",
    "chk_user_username_len": "Username must be at least 3 characters.",
    "chk_user_email_format": "Please enter a valid email address.",
    "chk_has_position": "Position must be 1 or more.",
    "chk_has_target_sets": "Target sets must be between 1 and 20.",
    "chk_has_target_reps": "Target reps must be between 1 and 100.",
    "chk_workout_times": "A workout can't end before it starts.",
    "chk_we_position": "Exercise position must be 1 or more.",
    "chk_we_superset": "Superset number must be 1 or more.",
    "chk_set_index": "Set number must be 1 or more.",
    "chk_set_type": "Set type must be warmup, normal, dropset, or failure.",
    "chk_set_weight": "Weight can't be negative.",
    "chk_set_reps": "Reps can't be negative.",
    "chk_set_distance": "Distance can't be negative.",
    "chk_set_duration": "Duration can't be negative.",
    "chk_set_rpe": "RPE must be between 1 and 10.",
    "chk_set_has_measurement": "A completed set needs reps, a duration, or a distance.",
    "chk_instruction_step": "Instruction step numbers must be 1 or more.",
}


def get_db():
    if "db" not in g:
        cfg = current_app.config
        params = dict(
            user=cfg["DB_USER"],
            password=cfg["DB_PASS"],
            database=cfg["DB_NAME"],
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
        )
        if cfg["INSTANCE_UNIX_SOCKET"]:
            params["unix_socket"] = cfg["INSTANCE_UNIX_SOCKET"]
        else:
            params["host"] = cfg["DB_HOST"]
            params["port"] = cfg["DB_PORT"]
        g.db = pymysql.connect(**params)
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=None):
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def query_one(sql, args=None):
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchone()


def execute(sql, args=None):
    """Runs an INSERT/UPDATE/DELETE/CALL and returns the cursor
    (use .lastrowid for new ids and .rowcount for affected rows)."""
    with get_db().cursor() as cur:
        cur.execute(sql, args)
        return cur


@contextmanager
def transaction():
    db = get_db()
    db.begin()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise


def error_message(exc):
    """Turns a MySQL error into a message that is safe to show users."""
    code = exc.args[0] if exc.args else None
    text = str(exc.args[1]) if len(exc.args) > 1 else ""
    if code == 3819:  # CHECK constraint violated
        for name, message in CHECK_MESSAGES.items():
            if f"'{name}'" in text:
                return message
        return "One of the values is out of range."
    if code == 1644:  # SIGNAL from a trigger or stored procedure
        return text
    if code == 1062:
        return "That already exists."
    if code == 1451:
        return "This is still used somewhere else, so it can't be deleted."
    if code == 1452:
        return "That item no longer exists."
    return "Something went wrong saving your changes. Please try again."
