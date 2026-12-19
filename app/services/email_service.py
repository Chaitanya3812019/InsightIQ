
"""Email delivery service for InsightIQ OTP verification."""

import smtplib
from email.message import EmailMessage
from flask import current_app


def send_otp_email(recipient_email, otp, purpose):
    """Send a six-digit OTP to the user's email address."""

    username = current_app.config.get("MAIL_USERNAME")
    password = current_app.config.get("MAIL_PASSWORD")
    sender = current_app.config.get("MAIL_DEFAULT_SENDER") or username

    if not username or not password or not sender:
        raise RuntimeError("Email SMTP settings are missing.")

    if purpose == "registration":
        subject = "Verify your InsightIQ account"
        heading = "Complete your registration"
    else:
        subject = "Reset your InsightIQ password"
        heading = "Password reset verification"

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = recipient_email

    message.set_content(
        f"""Hello,

{heading}

Your InsightIQ verification code is:

{otp}

This code expires in 5 minutes. Do not share it with anyone.

If you did not request this code, you can ignore this email.

Regards,
InsightIQ Team
"""
    )

    server = current_app.config.get("MAIL_SERVER", "smtp.gmail.com")
    port = current_app.config.get("MAIL_PORT", 587)

    with smtplib.SMTP(server, port, timeout=20) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(username, password)
        smtp.send_message(message)

    return True
