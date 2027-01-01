"""Application settings, read from environment variables or a local .env file."""
from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent
PLACEHOLDERS = {"", "changeme", "your_secret_key_here"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"  # development | production
    app_url: str = "http://localhost:8000"
    secret_key: str = ""
    data_dir: str = "./var"
    database_url: str = ""
    client_ip_header: str = ""  # set only when your own proxy always overwrites this header

    admin_email: str = ""
    admin_password: str = ""

    # AI (optional). One OpenRouter key powers text and image understanding.
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    ai_text_models: str = (
        "nvidia/nemotron-3-ultra-550b-a55b:free,z-ai/glm-5.3:free,google/gemma-4-31b-it:free"
    )
    ai_vision_models: str = "nvidia/nemotron-3.5-super-vl:free,google/gemma-4-31b-it:free"
    ai_timeout: float = 45.0

    # Voice (optional). Browsers fall back to their built-in speech engines.
    sarvam_api_key: str = ""

    # Email (optional). Needed for SOS emails, reminders and password resets.
    sendgrid_api_key: str = ""
    sendgrid_from_email: str = ""

    advocate_directory_enabled: bool = True
    saath_enabled: bool = True  # matching people who report the same person or company
    support_email: str = ""
    max_upload_mb: int = 15

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production" or bool(os.getenv("RAILWAY_ENVIRONMENT"))

    @property
    def resolved_database_url(self) -> str:
        url = self.database_url.strip()
        if not url:
            Path(self.data_dir).mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{Path(self.data_dir).resolve() / 'jurispath.db'}"
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def text_models(self) -> list[str]:
        return [m.strip() for m in self.ai_text_models.split(",") if m.strip()]

    @property
    def vision_models(self) -> list[str]:
        return [m.strip() for m in self.ai_vision_models.split(",") if m.strip()]

    @property
    def email_enabled(self) -> bool:
        return bool(self.sendgrid_api_key and self.sendgrid_from_email)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


def _resolve_secret(settings: Settings) -> str:
    key = settings.secret_key.strip()
    if key.lower() not in PLACEHOLDERS and len(key) >= 32:
        return key
    if settings.is_production:
        raise SystemExit(
            "\n[JurisPath] SECRET_KEY is missing or too short.\n"
            "It signs logins and encrypts user evidence, so production will not start without it.\n"
            "Create one with:  python -c \"import secrets; print(secrets.token_hex(32))\"\n"
            "then set it as the SECRET_KEY variable (Railway: service > Variables) and never change it.\n"
        )
    # Local development: keep a generated key on disk so data survives restarts.
    path = Path(settings.data_dir) / "dev_secret_key"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text().strip()


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if os.getenv("RAILWAY_ENVIRONMENT") and not settings.client_ip_header:
        settings.client_ip_header = "x-real-ip"  # written by Railway's edge proxy
    if domain := os.getenv("RAILWAY_PUBLIC_DOMAIN"):
        if "localhost" in settings.app_url:
            settings.app_url = f"https://{domain}"
    settings.secret_key = _resolve_secret(settings)
    return settings
