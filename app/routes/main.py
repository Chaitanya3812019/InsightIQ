"""Landing page, dashboard home and the user profile."""
from flask import (Blueprint, flash, redirect, render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import execute, query_all, query_one
from app.services.validators import validate_password
from app.utils import describe_history, login_required

bp = Blueprint("main", __name__)


def user_counts(user_id):
    """How many datasets / cleaned datasets / reports / questions this user has."""
    return query_one(
        "SELECT (SELECT COUNT(*) FROM datasets WHERE user_id = %s) AS datasets, "
        "(SELECT COUNT(*) FROM datasets WHERE user_id = %s AND status = 'cleaned') AS cleaned, "
        "(SELECT COUNT(*) FROM reports WHERE user_id = %s) AS reports, "
        "(SELECT COUNT(*) FROM saved_queries WHERE user_id = %s) AS questions",
        (user_id, user_id, user_id, user_id),
    )


@bp.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("main.dashboard"))
    return render_template("index.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    cleaned = query_all(
        "SELECT id, original_filename FROM datasets WHERE user_id = %s AND status = 'cleaned' "
        "ORDER BY uploaded_at DESC, id DESC", (uid,))
    recent = query_all(
        "SELECT id, original_filename, file_type, row_count, status, uploaded_at FROM datasets "
        "WHERE user_id = %s ORDER BY uploaded_at DESC, id DESC LIMIT 5", (uid,))
    activity = query_all(
        "SELECT h.analysis_type, h.title, h.summary, h.created_at, d.original_filename "
        "FROM analysis_history h JOIN datasets d ON d.id = h.dataset_id WHERE h.user_id = %s "
        "ORDER BY h.created_at DESC, h.id DESC LIMIT 8", (uid,))
    for row in activity:
        row["description"] = describe_history(row)

    featured_id = request.args.get("dataset", type=int)
    if featured_id not in [d["id"] for d in cleaned]:
        featured_id = cleaned[0]["id"] if cleaned else None
    return render_template("dashboard.html", counts=user_counts(uid), cleaned=cleaned,
                           recent=recent, activity=activity, featured_id=featured_id)


@bp.route("/profile")
@login_required
def profile():
    user = query_one("SELECT id, full_name, email, created_at FROM users WHERE id = %s",
                     (session["user_id"],))
    return render_template("profile.html", user=user, counts=user_counts(session["user_id"]))


@bp.route("/profile/name", methods=["POST"])
@login_required
def update_name():
    full_name = request.form.get("full_name", "").strip()
    if len(full_name) < 2 or len(full_name) > 100:
        flash("Name must be between 2 and 100 characters.", "danger")
    else:
        execute("UPDATE users SET full_name = %s WHERE id = %s", (full_name, session["user_id"]))
        session["user_name"] = full_name
        flash("Your name was updated.", "success")
    return redirect(url_for("main.profile"))


@bp.route("/profile/password", methods=["POST"])
@login_required
def change_password():
    current = request.form.get("current_password", "")
    new = request.form.get("new_password", "")
    confirm = request.form.get("confirm_password", "")
    user = query_one("SELECT password_hash FROM users WHERE id = %s", (session["user_id"],))

    errors = []
    if user is None or not check_password_hash(user["password_hash"], current):
        errors.append("Your current password is not correct.")
    errors.extend(validate_password(new, confirm))
    if not errors and check_password_hash(user["password_hash"], new):
        errors.append("The new password must be different from the current one.")

    if errors:
        for message in errors:
            flash(message, "danger")
    else:
        execute("UPDATE users SET password_hash = %s WHERE id = %s",
                (generate_password_hash(new), session["user_id"]))
        flash("Password changed successfully.", "success")
    return redirect(url_for("main.profile"))
