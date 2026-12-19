"""Application factory: builds and configures the Flask app."""
from pathlib import Path

import pymysql
from flask import Flask, abort, jsonify, render_template, request, session

from app.db import query_one
from app.services.ai_service import ai_enabled
from app.utils import csrf_is_valid, get_csrf_token
from config import Config


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if (app.config["SECRET_KEY"] == "dev-only-change-me"
            and not app.config["DEBUG"] and not app.config.get("TESTING")):
        raise RuntimeError("SECRET_KEY is not set. Add a long random value to your .env file.")

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["REPORT_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # ---- blueprints (each one is a group of related routes) ----
    from app.routes import ai, analysis, auth, datasets, main, reports

    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(datasets.bp)
    app.register_blueprint(analysis.bp)
    app.register_blueprint(ai.bp)
    app.register_blueprint(reports.bp)

    # ---- security: every POST must carry the session's CSRF token ----
    @app.before_request
    def protect_against_csrf():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if not csrf_is_valid():
                abort(400, description="Your form expired. Please go back and try again.")

    # ---- values every template can use ----
    @app.context_processor
    def inject_template_globals():
        active = None
        if "user_id" in session and session.get("active_dataset_id"):
            try:
                active = query_one(
                    "SELECT id, original_filename, status FROM datasets "
                    "WHERE id = %s AND user_id = %s",
                    (session["active_dataset_id"], session["user_id"]))
            except Exception:                    # never break an error page
                active = None
        return {
            "csrf_token": get_csrf_token,
            "currency": app.config["CURRENCY"],
            "current_user_name": session.get("user_name"),
            "current_user_email": session.get("user_email"),
            "active_dataset": active,
            "ai_configured": ai_enabled(app.config),
        }

    @app.template_filter("money")
    def money_filter(value):
        if value is None:
            return "-"
        return f"{app.config['CURRENCY']} {value:,.2f}"

    @app.template_filter("num")
    def number_filter(value):
        if value is None:
            return "-"
        return f"{value:,}"

    # ---- friendly error pages (JSON for /api/ URLs) ----
    def error_response(code, title, message):
        if request.path.startswith("/api/"):
            return jsonify({"error": message}), code
        return render_template("errors/error.html", code=code, title=title,
                               message=message), code

    @app.errorhandler(400)
    def bad_request(error):
        return error_response(400, "Bad request", error.description)

    @app.errorhandler(401)
    def unauthorized(error):
        return error_response(401, "Login required", "Please log in first.")

    @app.errorhandler(404)
    def not_found(error):
        return error_response(404, "Not found", "We could not find that page.")

    @app.errorhandler(413)
    def too_large(error):
        limit = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return error_response(413, "File too large", f"Maximum upload size is {limit} MB.")

    @app.errorhandler(pymysql.err.OperationalError)
    def database_unavailable(error):
        app.logger.error("MySQL connection problem: %s", error)
        return error_response(
            503, "Database unavailable",
            "InsightIQ could not connect to MySQL. Check that MySQL is running and that "
            "DB_HOST, DB_PORT, DB_USER, DB_PASSWORD and DB_NAME in your .env file are correct. "
            "Run: python scripts/check_setup.py")

    @app.errorhandler(500)
    def server_error(error):
        return error_response(500, "Server error", "Something went wrong on our side.")

    return app
