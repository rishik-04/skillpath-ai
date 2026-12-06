"""Optional SMTP email dispatcher with safe local dev-mode fallback."""

from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from typing import Tuple


def send_otp_email(recipient: str, subject: str, body: str) -> Tuple[bool, bool]:
    """
    Send an email via SMTP if SMTP_HOST is configured.
    Returns (sent_via_smtp, dev_mode).
    """
    smtp_host = os.getenv("SMTP_HOST", "").strip()
    if not smtp_host:
        return False, True

    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASSWORD", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user or "noreply@skillpath.ai")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_from
    msg["To"] = recipient
    msg.set_content(body)

    with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
        server.starttls()
        if smtp_user and smtp_pass:
            server.login(smtp_user, smtp_pass)
        server.send_message(msg)
    return True, False
