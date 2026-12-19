
"""Authentication, email OTP and password reset routes."""

import secrets
from datetime import datetime, timedelta

import pymysql
from flask import (
    Blueprint, current_app, flash, redirect,
    render_template, request, session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import execute, query_one
from app.services.email_service import send_otp_email
from app.services.validators import (
    is_safe_redirect, validate_registration, validate_password
)

bp = Blueprint("auth", __name__)

OTP_EXPIRY_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_SECONDS = 60


def create_otp(email, purpose, full_name=None, password_hash=None):
    """Generate, store and email a six-digit OTP."""

    recent = query_one(
        """
        SELECT id FROM email_otp_verifications
        WHERE email = %s AND purpose = %s
        AND created_at >= DATE_SUB(NOW(), INTERVAL 60 SECOND)
        ORDER BY id DESC LIMIT 1
        """,
        (email, purpose),
    )

    if recent:
        return False, "Please wait 60 seconds before requesting another code."

    otp = f"{secrets.randbelow(1000000):06d}"
    otp_hash = generate_password_hash(otp)

    execute(
        """
        DELETE FROM email_otp_verifications
        WHERE email = %s AND purpose = %s AND consumed_at IS NULL
        """,
        (email, purpose),
    )

    execute(
        """
        INSERT INTO email_otp_verifications
        (email, purpose, otp_hash, full_name, password_hash, expires_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            email,
            purpose,
            otp_hash,
            full_name,
            password_hash,
            datetime.now() + timedelta(minutes=OTP_EXPIRY_MINUTES),
        ),
    )

    try:
        send_otp_email(email, otp, purpose)
    except Exception:
        execute(
            """
            DELETE FROM email_otp_verifications
            WHERE email = %s AND purpose = %s AND consumed_at IS NULL
            """,
            (email, purpose),
        )
        raise

    return True, "Verification code sent to your email."

@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        errors = validate_registration(
            full_name, email, password, confirm
        )

        if not errors and query_one(
            "SELECT id FROM users WHERE email = %s", (email,)
        ):
            errors.append("An account with this email already exists.")

        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template(
                "auth/register.html",
                full_name=full_name,
                email=email
            )

        password_hash = generate_password_hash(password)

        try:
            sent, message = create_otp(
                email, "registration", full_name, password_hash
            )
        except Exception:
            current_app.logger.exception("Registration email failed")
            flash("Unable to send verification email. Check your email settings.", "danger")
            return render_template(
                "auth/register.html",
                full_name=full_name,
                email=email
            )

        if not sent:
            flash(message, "warning")
            return render_template(
                "auth/register.html",
                full_name=full_name,
                email=email
            )

        session["otp_email"] = email
        session["otp_purpose"] = "registration"

        flash(message, "success")
        return redirect(url_for("auth.verify_otp"))

    return render_template(
        "auth/register.html",
        full_name="",
        email=""
    )

@bp.route("/verify-otp", methods=["GET", "POST"])
def verify_otp():
    email = session.get("otp_email")
    purpose = session.get("otp_purpose")

    if not email or purpose not in ("registration", "password_reset"):
        flash("Please request a verification code first.", "warning")
        return redirect(url_for("auth.register"))

    if request.method == "POST":
        otp = request.form.get("otp", "").strip()

        record = query_one(
            """
            SELECT * FROM email_otp_verifications
            WHERE email = %s AND purpose = %s
            AND consumed_at IS NULL
            ORDER BY id DESC LIMIT 1
            """,
            (email, purpose),
        )

        if not record:
            flash("No active code found. Please request another.", "danger")
            return redirect(url_for("auth.verify_otp"))

        if record["expires_at"] <= datetime.now():
            flash("Your code has expired. Request a new one.", "danger")
            return redirect(url_for("auth.verify_otp"))

        if record["attempts"] >= OTP_MAX_ATTEMPTS:
            flash("Too many incorrect attempts. Request a new code.", "danger")
            return redirect(url_for("auth.verify_otp"))

        if not check_password_hash(record["otp_hash"], otp):
            execute(
                """
                UPDATE email_otp_verifications
                SET attempts = attempts + 1
                WHERE id = %s
                """,
                (record["id"],),
            )
            flash("Incorrect verification code.", "danger")
            return render_template("auth/verify_otp.html", email=email)

        if purpose == "registration":
            try:
                execute(
                    """
                    INSERT INTO users (full_name, email, password_hash)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        record["full_name"],
                        email,
                        record["password_hash"],
                    ),
                )
            except pymysql.err.IntegrityError:
                flash("An account with this email already exists.", "danger")
                return redirect(url_for("auth.login"))

            execute(
                """
                UPDATE email_otp_verifications
                SET consumed_at = NOW()
                WHERE id = %s
                """,
                (record["id"],),
            )

            session.pop("otp_email", None)
            session.pop("otp_purpose", None)

            flash("Email verified! Your account has been created.", "success")
            return redirect(url_for("auth.login"))

        execute(
            """
            UPDATE email_otp_verifications
            SET consumed_at = NOW()
            WHERE id = %s
            """,
            (record["id"],),
        )

        session.pop("otp_purpose", None)
        session["password_reset_email"] = email

        return redirect(url_for("auth.reset_password"))

    return render_template("auth/verify_otp.html", email=email)

@bp.route("/resend-otp", methods=["POST"])
def resend_otp():
    email = session.get("otp_email")
    purpose = session.get("otp_purpose")

    if not email or purpose not in ("registration", "password_reset"):
        flash("Please start the verification process again.", "warning")
        return redirect(url_for("auth.register"))

    full_name = None
    password_hash = None

    if purpose == "registration":
        previous = query_one(
            """
            SELECT full_name, password_hash
            FROM email_otp_verifications
            WHERE email = %s AND purpose = %s
            ORDER BY id DESC LIMIT 1
            """,
            (email, purpose),
        )

        if not previous:
            flash("Registration details not found. Please register again.", "warning")
            return redirect(url_for("auth.register"))

        full_name = previous["full_name"]
        password_hash = previous["password_hash"]

    try:
        sent, message = create_otp(
            email, purpose, full_name, password_hash
        )
    except Exception:
        current_app.logger.exception("OTP resend failed")
        flash("Unable to send email. Please try again later.", "danger")
        return redirect(url_for("auth.verify_otp"))

    flash(message, "success" if sent else "warning")
    return redirect(url_for("auth.verify_otp"))

@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        user = query_one(
            "SELECT id FROM users WHERE email = %s",
            (email,),
        )

        # Do not reveal whether an account exists.
        if user:
            try:
                sent, message = create_otp(
                    email, "password_reset"
                )
            except Exception:
                current_app.logger.exception(
                    "Password reset email failed"
                )
                flash(
                    "Unable to send email. Please try again later.",
                    "danger",
                )
                return render_template(
                    "auth/forgot_password.html"
                )

            if not sent:
                flash(message, "warning")
                return render_template(
                    "auth/forgot_password.html"
                )

            session["otp_email"] = email
            session["otp_purpose"] = "password_reset"

            flash(message, "success")
            return redirect(url_for("auth.verify_otp"))

        flash(
            "If an account exists for that email, "
            "a verification code has been sent.",
            "info",
        )
        return redirect(url_for("auth.login"))

    return render_template("auth/forgot_password.html")

@bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    email = session.get("password_reset_email")

    if not email:
        flash("Please verify your email first.", "warning")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        errors = validate_password(password, confirm)

        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("auth/reset_password.html")

        execute(
            """
            UPDATE users
            SET password_hash = %s
            WHERE email = %s
            """,
            (generate_password_hash(password), email),
        )

        session.pop("password_reset_email", None)
        session.pop("otp_email", None)

        flash("Password reset successfully. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html")

@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = query_one(
            "SELECT * FROM users WHERE email = %s",
            (email,),
        )

        if user is None or not check_password_hash(
            user["password_hash"], password
        ):
            flash("Invalid email or password.", "danger")
            return render_template(
                "auth/login.html", email=email
            ), 401

        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        session.permanent = True

        next_page = request.args.get("next", "")

        if is_safe_redirect(next_page):
            return redirect(next_page)

        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html", email="")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.index"))

\

