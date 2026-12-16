"""Email delivery behind one interface.

SmtpMailer sends through any SMTP account (QQ Mail / 163 Mail for the MVP —
use the account's SMTP *authorisation code*, not the login password).
OutboxMailer writes .eml files to data/outbox so the whole flow works and
can be demoed with no email account; open the .eml in any mail client.

Configure SMTP with environment variables:
  RDK_SMTP_HOST   e.g. smtp.qq.com or smtp.163.com
  RDK_SMTP_PORT   465 (SSL, default)
  RDK_SMTP_USER   full address, e.g. 12345@qq.com
  RDK_SMTP_PASS   SMTP authorisation code
  RDK_SMTP_FROM   optional display sender, defaults to RDK_SMTP_USER
"""
from __future__ import annotations

import os
import re
import smtplib
import ssl
import time
from email.message import EmailMessage
from typing import Protocol

from . import config


class Mailer(Protocol):
    def send(self, to: str, subject: str, html: str, text: str,
             attachments: list[tuple[str, bytes, str]]) -> str: ...


def _build(sender: str, to: str, subject: str, html: str, text: str,
           attachments: list[tuple[str, bytes, str]]) -> EmailMessage:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, to, subject
    msg.set_content(text)
    msg.add_alternative(html, subtype="html")
    for name, data, mime in attachments:
        maintype, subtype = mime.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
    return msg


class SmtpMailer:
    def __init__(self, host: str, port: int, user: str, password: str, sender: str | None = None) -> None:
        self.host, self.port, self.user, self.password = host, port, user, password
        self.sender = sender or user

    def send(self, to, subject, html, text, attachments) -> str:
        msg = _build(self.sender, to, subject, html, text, attachments)
        ctx = ssl.create_default_context()
        if self.port == 465:
            with smtplib.SMTP_SSL(self.host, self.port, context=ctx, timeout=30) as s:
                s.login(self.user, self.password)
                s.send_message(msg)
        else:
            with smtplib.SMTP(self.host, self.port, timeout=30) as s:
                s.starttls(context=ctx)
                s.login(self.user, self.password)
                s.send_message(msg)
        return f"sent via {self.host}"


class OutboxMailer:
    def send(self, to, subject, html, text, attachments) -> str:
        config.ensure_dirs()
        msg = _build("rdk-supervisor@localhost", to, subject, html, text, attachments)
        safe = re.sub(r"[^A-Za-z0-9]+", "_", to)[:40]
        path = config.OUTBOX_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}_{safe}.eml"
        path.write_bytes(bytes(msg))
        (path.with_suffix(".html")).write_text(html)
        return f"saved to outbox: {path.name}"


def get_mailer() -> Mailer:
    host = os.environ.get("RDK_SMTP_HOST")
    user = os.environ.get("RDK_SMTP_USER")
    pw = os.environ.get("RDK_SMTP_PASS")
    if host and user and pw:
        return SmtpMailer(host, int(os.environ.get("RDK_SMTP_PORT", "465")), user, pw,
                          os.environ.get("RDK_SMTP_FROM"))
    return OutboxMailer()
