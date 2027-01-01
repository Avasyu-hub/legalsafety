"""Encryption at rest, password hashing and signed values. Everything derives from SECRET_KEY."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.config import get_settings


@lru_cache
def _derive(purpose: str) -> bytes:
    hkdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"jurispath-v1", info=purpose.encode())
    return hkdf.derive(get_settings().secret_key.encode())


@lru_cache
def _fernet(purpose: str) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(_derive(purpose)))


def encrypt(data: bytes, purpose: str = "storage") -> bytes:
    return _fernet(purpose).encrypt(data)


def decrypt(data: bytes, purpose: str = "storage") -> bytes:
    return _fernet(purpose).decrypt(bytes(data))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hash_token(token: str) -> str:
    """Tokens are stored hashed, so a database leak does not leak live sessions or links."""
    return hmac.new(_derive("token-hash"), token.encode(), hashlib.sha256).hexdigest()


def match_code(value: str) -> str:
    """Keyed fingerprint: equal values match, but nobody can turn it back without SECRET_KEY."""
    return hmac.new(_derive("saath-match"), value.encode(), hashlib.sha256).hexdigest()


def new_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def _scrypt(secret: str, salt: bytes) -> bytes:
    return hashlib.scrypt(secret.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"scrypt${salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        _scrypt(password, b"0" * 16)  # keep timing similar for unknown accounts
        return False
    _, salt, digest = stored.split("$")
    return hmac.compare_digest(_scrypt(password, bytes.fromhex(salt)).hex(), digest)


# --- Survivor vault: files are locked with a key only the PIN (or a share code) can open --------

def wrap_key(dek: bytes, secret: str, salt: bytes) -> bytes:
    kek = Fernet(base64.urlsafe_b64encode(_scrypt(secret, salt)))
    return encrypt(kek.encrypt(dek), "vault-wrap")


def unwrap_key(wrapped: bytes, secret: str, salt: bytes) -> bytes | None:
    kek = Fernet(base64.urlsafe_b64encode(_scrypt(secret, salt)))
    try:
        return kek.decrypt(decrypt(wrapped, "vault-wrap"))
    except InvalidToken:
        return None


# --- Signed, expiring values ---------------------------------------------------------------------

def seal(payload: dict, purpose: str, ttl_seconds: int) -> str:
    body = {**payload, "exp": int(time.time()) + ttl_seconds}
    return encrypt(json.dumps(body).encode(), purpose).decode()


def unseal(token: str, purpose: str) -> dict | None:
    try:
        body = json.loads(decrypt(token.encode(), purpose))
    except (InvalidToken, ValueError):
        return None
    return body if body.get("exp", 0) > time.time() else None


def sign_manifest(message: str) -> str:
    return hmac.new(_derive("provenance"), message.encode(), hashlib.sha256).hexdigest()
