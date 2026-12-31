"""Provenance Pack: a signed record that a file existed, unchanged, at a given time."""
from __future__ import annotations

import hmac
import json

from app.config import get_settings
from app.crypto import sign_manifest

FIELDS = ("sha256", "size", "recorded_at")


def seal(sha256: str, size: int, recorded_at: str) -> str:
    """Self-contained seal: time and size travel with the signature, so checking needs only the file."""
    message = json.dumps([sha256, size, recorded_at], separators=(",", ":"))
    return f"JP1.{size}.{recorded_at.replace(' ', 'T')}.{sign_manifest(message)}"


def check(sha256: str, value: str) -> dict:
    parts = value.strip().split(".")
    if len(parts) != 4 or parts[0] != "JP1" or not parts[1].isdigit():
        return {"valid": False, "message": "That is not a JurisPath seal. Copy the whole line that starts with JP1."}
    size, stamp = int(parts[1]), parts[2].replace("T", " ")
    good = hmac.compare_digest(seal(sha256, size, stamp), value.strip())
    return {"valid": good, "recorded_at": stamp if good else None,
            "message": f"Match. This exact file was recorded on {stamp} UTC and has not changed since." if good
            else "No match. The file has changed, or this seal belongs to a different file."}


def manifest(item, sha256: str, size: int, recorded_at: str, **extra) -> dict:
    return {"filename": item, "sha256": sha256, "size": size, "recorded_at": recorded_at, "seal": seal(sha256, size, recorded_at),
            "verify_url": get_settings().app_url.rstrip("/") + "/provenance", **extra}
