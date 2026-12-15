"""Send the digest over SMTP. Gmail: use an App Password, not your login.

Credentials come from the environment (.env is loaded by cli._load_env):
SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, MAIL_TO. run.ps1 can also inject
SMTP_PASS from the legacy .secrets/gmail.xml credential file, so an existing
setup-email.ps1 password keeps working without retyping.
"""
from __future__ import annotations

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path


def send(subject: str, html_body: str, attachments: list[str | Path] = (),
         text_body: str | None = None) -> None:
    host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.environ["SMTP_USER"]
    password = os.environ["SMTP_PASS"]
    to_addr = os.getenv("MAIL_TO", user)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = user
    msg["To"] = to_addr
    msg.set_content(text_body or "This digest is HTML. Open it in an HTML-capable client.")
    msg.add_alternative(html_body, subtype="html")
    for path in attachments:
        p = Path(path)
        if p.exists():
            msg.add_attachment(p.read_bytes(), maintype="application",
                               subtype="octet-stream", filename=p.name)

    with smtplib.SMTP(host, port, timeout=30) as s:
        s.starttls()
        s.login(user, password)
        s.send_message(msg)
    print(f"  mailed -> {to_addr}")


def send_failure(note: str, log_file: str | Path | None = None) -> None:
    """'The run failed' mail — sent by `run.ps1` / `python -m jobhunt failure`
    so a broken overnight run never fails silently."""
    today = __import__("datetime").datetime.now().strftime("%Y-%m-%d")
    body = f"Job Hunt FAILED {today} - no digest produced\n\n{note}\n"
    attachments: list[Path] = []
    if log_file and Path(log_file).exists():
        lines = Path(log_file).read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
        body += "\nLast lines of the log:\n" + "\n".join(lines)
        attachments.append(Path(log_file))
    html_body = ("<html><body><pre style='font-family:monospace;font-size:13px;'>"
                 + body.replace("&", "&amp;").replace("<", "&lt;") +
                 "</pre></body></html>")
    send(f"Job Hunt FAILED {today} - no results produced", html_body,
         attachments=attachments, text_body=body)
