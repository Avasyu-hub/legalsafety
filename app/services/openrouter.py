"""OpenRouter client for LLM calls: Legal DNA extraction and procedure step generation."""
import json
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import HTTPException, status
from pydantic import ValidationError

from app.models.legal_dna import LegalDNAResponse, KeyEvent


LEGAL_DNA_FIELDS = {
    "disputetype": "disputeType",
    "disputetypeconfidence": "disputeTypeConfidence",
    "claimant": "claimant",
    "claimantconfidence": "claimantConfidence",
    "respondent": "respondent",
    "respondentconfidence": "respondentConfidence",
    "amount": "amount",
    "amountconfidence": "amountConfidence",
    "keyevents": "keyEvents",
    "currentstatus": "currentStatus",
    "currentstatusconfidence": "currentStatusConfidence",
    "missingdata": "missingData",
    "detectedlanguage": "detectedLanguage",
    "transcribedtext": "transcribedText",
}

KEY_EVENT_FIELDS = {
    "date": "date",
    "description": "description",
    "confidence": "confidence",
}


def _normalize_legal_dna_keys(data: dict) -> dict:
    """Normalize LLM JSON keys to expected camelCase, case-insensitively."""
    normalized = {}
    for key, value in data.items():
        lower_key = key.lower()
        if lower_key in LEGAL_DNA_FIELDS:
            normalized_key = LEGAL_DNA_FIELDS[lower_key]
        else:
            normalized_key = key
        if normalized_key == "keyEvents" and isinstance(value, list):
            normalized[normalized_key] = [
                _normalize_key_event_keys(event) if isinstance(event, dict) else event
                for event in value
            ]
        else:
            normalized[normalized_key] = value
    return normalized


def _normalize_key_event_keys(event: dict) -> dict:
    """Normalize KeyEvent keys to expected camelCase, case-insensitively."""
    normalized = {}
    for key, value in event.items():
        lower_key = key.lower()
        normalized_key = KEY_EVENT_FIELDS.get(lower_key, key)
        normalized[normalized_key] = value
    return normalized

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"


def _load_project_env() -> None:
    """Load .env while preserving compatibility with UTF-8 and UTF-16 editors."""
    env_file = Path(".env")
    if not env_file.exists():
        return
    with env_file.open("rb") as handle:
        bom = handle.read(2)
    load_dotenv(env_file, encoding="utf-16" if bom in {b"\xff\xfe", b"\xfe\xff"} else "utf-8")


_load_project_env()


def _content_from_response(body: dict) -> str:
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter returned an unexpected response shape",
        ) from exc
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter returned an empty model response",
        )
    content = content.strip()
    if content.startswith("```") and content.endswith("```"):
        content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    return content


async def _post_to_openrouter(
    system_prompt: str,
    user_prompt: str,
    x_title: str = "Nyaya360",
) -> str:
    """Make one OpenRouter request and return the raw content string."""
    print(f"[openrouter] POST /api/v1/chat/completions (model={OPENROUTER_MODEL})")
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        print("[openrouter] OPENROUTER_API_KEY is not configured")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OPENROUTER_API_KEY is not configured",
        )

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "X-Title": x_title,
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(75.0, connect=15.0)) as client:
            response = await client.post(OPENROUTER_CHAT_URL, headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        print("[openrouter] request timed out")
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="OpenRouter request timed out; please try again",
        ) from exc
    except httpx.HTTPError as exc:
        print(f"[openrouter] request failed: {type(exc).__name__}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not reach OpenRouter",
        ) from exc

    print(f"[openrouter] response status={response.status_code}")
    if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="OpenRouter free-tier rate limit reached; please try again later",
        )
    if response.status_code in {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN}:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenRouter API key was rejected or is unavailable",
        )
    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter could not complete the request",
        )

    return _content_from_response(response.json())


async def generate_legal_dna(system_prompt: str, user_prompt: str) -> LegalDNAResponse:
    """Request one JSON-only Legal DNA response and validate its complete schema."""
    print(f"[openrouter] generate_legal_dna invoked (model={OPENROUTER_MODEL})")
    content = ""
    try:
        content = await _post_to_openrouter(system_prompt, user_prompt, x_title="Nyaya360 Legal DNA")
        print(f"[openrouter] raw model response received ({len(content)} chars):\n{content}")
        parsed = json.loads(content)
        normalized = _normalize_legal_dna_keys(parsed)
        result = LegalDNAResponse.model_validate(normalized)
        print("[openrouter] response JSON validated against LegalDNAResponse")
        return result
    except (ValueError, ValidationError, json.JSONDecodeError) as exc:
        print(f"[openrouter] invalid model JSON: {type(exc).__name__}: {exc}")
        print(f"[openrouter] raw model response:\n{content}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter returned invalid Legal DNA JSON; please try again",
        ) from exc
    except Exception as exc:
        print(f"[openrouter] UNEXPECTED ERROR during validation: {type(exc).__name__}: {exc}")
        print(f"[openrouter] raw model response:\n{content}")
        raise


async def generate_procedure_steps(system_prompt: str, user_prompt: str) -> list[dict]:
    """Request a JSON array of procedure steps and return as a raw list of dicts.

    Validation into ProcedureStep models is done by the caller (service layer)
    to keep this function schema-agnostic and easily testable via mocking.
    """
    print("[openrouter] generate_procedure_steps invoked")
    try:
        content = await _post_to_openrouter(
            system_prompt, user_prompt, x_title="Nyaya360 Justice Router"
        )
        # The model must return either a bare JSON array or {"steps": [...]}
        parsed = json.loads(content)
        if isinstance(parsed, list):
            return parsed
        if isinstance(parsed, dict):
            # Accept various key names case-insensitively
            lower_parsed = {k.lower(): v for k, v in parsed.items()}
            for key in ("steps", "proceduresteps", "procedure_steps"):
                if key in lower_parsed and isinstance(lower_parsed[key], list):
                    return lower_parsed[key]
        print("[openrouter] generate_procedure_steps: unexpected shape, returning empty")
        return []
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"[openrouter] generate_procedure_steps JSON error: {type(exc).__name__}")
        print(f"[openrouter] raw model response:\n{content}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter returned invalid procedure steps JSON; please try again",
        ) from exc
