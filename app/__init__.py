from decimal import Decimal

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError, CSRFProtect

from . import db
from .config import Config

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set. Copy .env.example to .env and fill it in.")

    csrf.init_app(app)
    app.teardown_appcontext(db.close_db)

    from . import auth, csv_io, history, library, profile, routines, workouts
    for module in (auth, history, workouts, library, routines, csv_io, profile):
        app.register_blueprint(module.bp)

    @app.template_filter("num")
    def format_number(value):
        if value is None:
            return ""
        if isinstance(value, (Decimal, float)):
            return f"{value:.2f}".rstrip("0").rstrip(".")
        return value

    @app.template_filter("mmss")
    def format_seconds(value):
        if value is None:
            return ""
        return f"{int(value) // 60}:{int(value) % 60:02d}"

    @app.errorhandler(403)
    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", message="That page doesn't exist or isn't yours."), 404

    @app.errorhandler(CSRFError)
    def bad_csrf(_e):
        return render_template("error.html", message="Your form expired. Go back, refresh, and try again."), 400

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("error.html", message="Something went wrong on our end."), 500

    return app
