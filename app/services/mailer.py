"""Email through SendGrid. Returns whether it was accepted; callers must report failures honestly."""
from __future__ import annotations

import logging

import httpx

from app.config import get_settings

log = logging.getLogger("jurispath.mail")


def send(to: str, subject: str, text: str) -> bool:
    settings = get_settings()
    if not settings.email_enabled:
        return False
    try:
        reply = httpx.post("https://api.sendgrid.com/v3/mail/send", timeout=12,
                           headers={"Authorization": f"Bearer {settings.sendgrid_api_key}"},
                           json={"personalizations": [{"to": [{"email": to}]}], "from": {"email": settings.sendgrid_from_email, "name": "JurisPath"},
                                 "subject": subject, "content": [{"type": "text/plain", "value": text}]})
        if reply.status_code >= 300:
            log.error("Email refused (HTTP %s)", reply.status_code)
        return reply.status_code < 300
    except httpx.HTTPError as exc:
        log.error("Email failed: %s", type(exc).__name__)
        return False
