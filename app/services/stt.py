"""Sarvam Saaras v3 speech-to-text client."""
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException, status


def _load_project_env() -> None:
    """Load the existing .env without assuming its editor's text encoding."""
    env_file = Path(".env")
    if not env_file.exists():
        return
    with env_file.open("rb") as handle:
        bom = handle.read(2)
    encoding = "utf-16" if bom in {b"\xff\xfe", b"\xfe\xff"} else "utf-8"
    load_dotenv(env_file, encoding=encoding)


_load_project_env()

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
LANGUAGE_CODES = {"en": "en-IN", "hi": "hi-IN", "bn": "bn-IN", "hinglish": "unknown"}


async def transcribe_audio(filename: str, content: bytes, content_type: str | None, language: str) -> str:
    """Submit one short audio file to Sarvam's documented synchronous REST API."""
    api_key = os.getenv("SARVAM_API_KEY")
    if not api_key:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="SARVAM_API_KEY is not configured")

    files = {"file": (filename, content, content_type or "application/octet-stream")}
    data = {"model": "saaras:v3", "mode": "transcribe", "language_code": LANGUAGE_CODES[language]}
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(SARVAM_STT_URL, headers={"api-subscription-key": api_key}, files=files, data=data)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail="Sarvam transcription request timed out") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Could not reach Sarvam transcription service") from exc

    if response.status_code >= 400:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Sarvam transcription failed")
    try:
        transcript = response.json().get("transcript", "").strip()
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Sarvam returned an invalid response") from exc
    if not transcript:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No speech could be transcribed from the audio")
    return transcript
