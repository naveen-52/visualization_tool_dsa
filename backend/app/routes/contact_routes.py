from flask import Blueprint, request, jsonify, current_app
from flask_mail import Message
from datetime import datetime
import os
import re
import smtplib
import logging

from app.utils.rate_limit import rate_limit

contact_bp = Blueprint("contact", __name__)

logger = logging.getLogger("contact")

_EMAIL_RE = re.compile(r"^[^@\s\r\n]+@[^@\s\r\n]+\.[^@\s\r\n]+$")


def _sanitize_header_val(val: str) -> str:
    return val.replace("\r", " ").replace("\n", " ").strip()


@contact_bp.route("/contact", methods=["POST"])
@rate_limit("contact", 5, "RATE_LIMIT_CONTACT_RPM")
def send_contact_email():
    """
    Receives JSON from the contact form, validates it, and sends an email
    to the administrator via Flask-Mail (SMTP).
    """
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"success": False, "error": "Invalid request payload."}), 400

    raw_name = data.get("name", "")
    raw_email = data.get("email", "")
    raw_subject = data.get("subject", "")
    raw_message = data.get("message", "")

    if not all(isinstance(v, str) for v in (raw_name, raw_email, raw_subject, raw_message)):
        return jsonify({"success": False, "error": "All fields must be strings."}), 400

    name = _sanitize_header_val(raw_name)
    email = _sanitize_header_val(raw_email)
    subject = _sanitize_header_val(raw_subject)
    message = raw_message.strip()

    missing = [f for f, v in [("Full Name", name), ("Email", email),
                               ("Subject", subject), ("Message", message)] if not v]
    if missing:
        return jsonify({
            "success": False,
            "error": f"Missing required fields: {', '.join(missing)}."
        }), 422

    if len(name) > 120 or len(email) > 254 or len(subject) > 200 or len(message) > 4000:
        return jsonify({"success": False, "error": "One or more fields exceed maximum allowed length."}), 422

    if not _EMAIL_RE.match(email):
        return jsonify({"success": False, "error": "Invalid email address format."}), 422

    mail_server = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    mail_port = os.environ.get("MAIL_PORT", "587")
    mail_use_tls = os.environ.get("MAIL_USE_TLS", "True")
    mail_use_ssl = os.environ.get("MAIL_USE_SSL", "False")
    mail_username = os.environ.get("MAIL_USERNAME", "")
    mail_password = os.environ.get("MAIL_PASSWORD", "")
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip()

    placeholder_user = "your_sender_gmail@gmail.com"
    placeholder_pass = "your_16char_app_password"
    placeholder_admin = "admin@example.com"

    if (
        not mail_username
        or mail_username == placeholder_user
        or not mail_password
        or mail_password == placeholder_pass
        or not admin_email
        or admin_email == placeholder_admin
    ):
        logger.error("[CONTACT] SMTP or ADMIN_EMAIL credentials are not configured.")
        return jsonify({"success": False, "error": "Email service is not configured."}), 500

    port_int = int(mail_port)
    try:
        if mail_use_ssl.lower() == "true":
            with smtplib.SMTP_SSL(mail_server, port_int, timeout=10) as smtp_test:
                smtp_test.ehlo()
        else:
            with smtplib.SMTP(mail_server, port_int, timeout=10) as smtp_test:
                smtp_test.ehlo()
                if mail_use_tls.lower() == "true":
                    smtp_test.starttls()
                    smtp_test.ehlo()
    except Exception as conn_err:
        logger.error("[CONTACT] SMTP connectivity test failed: %s", type(conn_err).__name__)
        return jsonify({"success": False, "error": "Email service is temporarily unavailable."}), 500

    submitted_at = datetime.now().strftime("%d %B %Y, %I:%M %p")
    body = f"""\
--------------------------------------------------
New Feedback Received

Full Name:
{name}

Email Address:
{email}

Subject:
{subject}

Message:
{message}

Submitted At:
{submitted_at}
--------------------------------------------------

Sent from NEC AlgoViz Contact Form
"""

    try:
        mail = current_app.extensions.get("mail")
        if mail is None:
            raise RuntimeError("Flask-Mail extension is not registered.")

        msg = Message(
            subject="New Feedback Received - NEC AlgoViz",
            recipients=[admin_email],
            body=body,
            reply_to=email,
        )
        mail.send(msg)
        logger.info("[CONTACT] Feedback email dispatched successfully.")
        return jsonify({"success": True}), 200

    except smtplib.SMTPException as smtp_err:
        logger.error("[CONTACT] SMTP error while sending email: %s", type(smtp_err).__name__)
        return jsonify({"success": False, "error": "Failed to send email via mail server."}), 500

    except Exception as exc:
        logger.error("[CONTACT] Unexpected error: %s", type(exc).__name__)
        return jsonify({"success": False, "error": "Failed to send feedback email."}), 500
