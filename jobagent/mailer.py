"""SMTP sender (Gmail app password works). Only called when the user passes --send / failure --send."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from typing import Mapping, Optional

from jobagent.config import ConfigError


class MailError(RuntimeError):
    """SMTP failure. Never includes the password."""


def smtp_settings(env: Mapping[str, str]) -> dict[str, object]:
    host = (env.get("SMTP_HOST") or "").strip()
    user = (env.get("SMTP_USER") or "").strip()
    password = env.get("SMTP_PASS") or ""
    to = (env.get("MAIL_TO") or "").strip()
    missing = [k for k, v in (("SMTP_HOST", host), ("SMTP_USER", user), ("SMTP_PASS", password), ("MAIL_TO", to)) if not v]
    if missing:
        raise ConfigError(f"Email is not configured. Set {', '.join(missing)} in .env (see .env.example).")
    try:
        port = int(env.get("SMTP_PORT") or 587)
    except ValueError as exc:
        raise ConfigError("SMTP_PORT must be a number") from exc
    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "to": to,
        "from": (env.get("MAIL_FROM") or user).strip(),
    }


def send_email(
    env: Mapping[str, str],
    subject: str,
    html_body: str,
    text_body: str,
    to: Optional[str] = None,
    attachments: Optional[list[tuple[str, bytes]]] = None,
) -> str:
    cfg = smtp_settings(env)
    recipient = to or str(cfg["to"])
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = str(cfg["from"])
    msg["To"] = recipient
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")

    if attachments:
        for filename, data in attachments:
            msg.add_attachment(data, maintype="application", subtype="octet-stream", filename=filename)

    context = ssl.create_default_context()
    try:
        if int(cfg["port"]) == 465:
            server: smtplib.SMTP = smtplib.SMTP_SSL(str(cfg["host"]), int(cfg["port"]), context=context, timeout=30)
        else:
            server = smtplib.SMTP(str(cfg["host"]), int(cfg["port"]), timeout=30)
        with server:
            server.ehlo()
            if int(cfg["port"]) != 465:
                server.starttls(context=context)
                server.ehlo()
            server.login(str(cfg["user"]), str(cfg["password"]))
            server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        raise MailError(f"SMTP send failed: {type(exc).__name__}: {exc}") from exc
    return recipient


def build_failure_notice(note: str, run_id: str) -> tuple[str, str, str]:
    subject = f"[jobagent] FAILED run {run_id}"
    text = f"jobagent run {run_id} FAILED.\n\nNote:\n{note}\n\nNothing was applied to or sent to employers."
    html_body = (
        "<html><body style=\"font-family:Arial,sans-serif;color:#1e293b;\">"
        f"<h2 style=\"color:#b91c1c;\">jobagent run {run_id} FAILED</h2>"
        f"<pre style=\"background:#f8fafc;padding:12px;white-space:pre-wrap;\">{_esc(note)}</pre>"
        "<p>Nothing was applied to or sent to employers.</p></body></html>"
    )
    return subject, html_body, text


def _esc(text: str) -> str:
    import html

    return html.escape(text)
