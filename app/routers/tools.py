"""Stand-alone tools: ScamShield, LegalLens, ROI, provenance and voice."""
from __future__ import annotations

import base64
import logging
from typing import Literal

import httpx
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.config import get_settings
from app.deps import DOCUMENT_TYPES, file_response, limit, read_upload
from app.models import now
from app.services import ai, extract, lens, pdf, provenance, roi, scam
from app.services.kb import CATEGORIES, EVIDENCE_KINDS, HELPLINES, PORTALS, STATES

log = logging.getLogger("jurispath.voice")
router = APIRouter(prefix="/api", tags=["tools"])


@router.get("/meta")
def meta():
    return {"categories": [{"key": c.key, "label": c.label, "icon": c.icon, "blurb": c.blurb, "sensitive": c.sensitive} for c in CATEGORIES.values()],
            "states": STATES, "evidence_kinds": EVIDENCE_KINDS, "contract_types": {k: v[0] for k, v in lens.TYPES.items()},
            "helplines": [{"number": n, "label": label} for n, label in HELPLINES],
            "portals": [dict(zip(("name", "url", "about", "group", "note"), p, strict=True)) for p in PORTALS]}


@router.post("/tools/scam", dependencies=[limit("scam", 40, 3600)])
def scam_check(text: str = Form("", max_length=8000), file: UploadFile | None = File(None), allow_ai: bool = Form(False)):
    method = ""
    if file is not None and file.filename:
        _, mime, data = read_upload(file, {".png", ".jpg", ".jpeg", ".webp"})
        seen, method = extract.extract_text(mime, data, allow_ai=allow_ai)
        text = f"{text}\n{seen}".strip()
        if not seen.strip():
            raise HTTPException(422, "We could not read any text in that image. Please paste the message as text.")
    if len(text.strip()) < 5:
        raise HTTPException(422, "Paste a message or link, or choose a screenshot.")
    return {**scam.check(text), "read_text": text[:3000] if method else ""}


@router.post("/tools/lens", dependencies=[limit("lens", 20, 3600)])
def lens_check(text: str = Form("", max_length=100_000), file: UploadFile | None = File(None), doc_type: str = Form("auto"), language: str = Form("en"), allow_ai: bool = Form(False)):
    if file is not None and file.filename:
        _, mime, data = read_upload(file, DOCUMENT_TYPES | {".docx"})
        text, method = extract.extract_text(mime, data, allow_ai=allow_ai)
        if method == "locked":
            raise HTTPException(422, "This PDF has a password. Remove it and try again.")
        if not text.strip():
            raise HTTPException(422, "We could not read any text in that file. Try a clearer scan, or paste the text.")
    if len(text.strip()) < 80:
        raise HTTPException(422, "Please add the contract text or a file. We need at least a few sentences.")
    return lens.analyse(text, doc_type, language)


class RoiInput(BaseModel):
    category: Literal["consumer", "tenancy", "employment", "money_recovery", "cheque_bounce", "property", "other"]
    amount: float = Field(gt=0, le=1e11)
    state: str = Field(default="", max_length=60)
    evidence: Literal["strong", "some", "little"] = "some"
    complexity: Literal["simple", "moderate", "complex"] = "simple"
    use_advocate: bool = True
    hearing_fee: float = Field(default=5000, ge=0, le=1_000_000)
    daily_income: float = Field(default=800, ge=0, le=1_000_000)


@router.post("/tools/roi")
def roi_calc(body: RoiInput):
    return roi.calculate(**body.model_dump())


class SealInput(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    size: int = Field(ge=1, le=10**12)
    mime: str = Field(default="", max_length=100)
    note: str = Field(default="", max_length=300)
    location: str = Field(default="", max_length=80)


@router.post("/tools/provenance/seal", dependencies=[limit("seal", 40, 3600)])
def seal(body: SealInput):
    """Only the fingerprint is sent; the file never leaves the person's device."""
    data = provenance.manifest(body.filename, body.sha256, body.size, f"{now():%Y-%m-%d %H:%M:%S}", mime=body.mime, note=body.note, location=body.location, source="JurisPath provenance tool")
    return {**data, "pdf": base64.b64encode(pdf.manifest_pdf(data)).decode()}


class SealCheck(BaseModel):
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    seal: str = Field(max_length=300)


@router.post("/tools/provenance/check", dependencies=[limit("sealcheck", 60, 3600)])
def check_seal(body: SealCheck):
    return provenance.check(body.sha256, body.seal)


class Translate(BaseModel):
    items: list[str] = Field(min_length=1, max_length=40)
    language: Literal["hi", "bn", "hinglish"]


@router.post("/tools/translate", dependencies=[limit("translate", 40, 3600)])
def translate(body: Translate):
    source = [i[:1200] for i in body.items]
    if sum(map(len, source)) > 12_000:
        raise HTTPException(422, "That is too much text to translate at once.")
    try:
        reply = ai.ask_json(f"Translate each item into simple everyday {ai.LANGUAGES[body.language]}. Keep Act names, section numbers, amounts, phone numbers and names unchanged. "
                            'Same number of items, same order. JSON: {"items": ["..."]}', "\n".join(f"{i}. {t}" for i, t in enumerate(source, 1)), max_tokens=6000)
    except ai.AIUnavailable as exc:
        raise HTTPException(503, "Translation is not available right now.") from exc
    items = reply.get("items")
    if not isinstance(items, list) or len(items) != len(source):
        raise HTTPException(502, "Translation did not work this time. Please try again.")
    return {"items": [ai.clean(i, 3000) for i in items]}


# --- Voice (Sarvam). The browser's own speech engine is the fallback. ----------------------------

CODES = {"en": "en-IN", "hi": "hi-IN", "bn": "bn-IN", "hinglish": "hi-IN"}
SPEAKERS = {"judge": "aditya", "lawyer": "priya", "mascot": "simran"}


def _voice_key() -> str:
    if not (key := get_settings().sarvam_api_key):
        raise HTTPException(503, "Server voice is not switched on. Your browser's own voice will be used.")
    return key


@router.post("/voice/transcribe", dependencies=[limit("stt", 40, 3600)])
def transcribe(file: UploadFile = File(...), language: str = Form("en")):
    key = _voice_key()
    name, mime, data = read_upload(file, {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4"})
    mime = mime.replace("video/", "audio/")
    try:
        reply = httpx.post("https://api.sarvam.ai/speech-to-text", headers={"api-subscription-key": key}, files={"file": (name, data, mime)},
                           data={"model": "saaras:v3", "language_code": CODES.get(language, "unknown")}, timeout=40)
        reply.raise_for_status()
        return {"text": str(reply.json().get("transcript") or "").strip()}
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Transcription failed: %s", type(exc).__name__)
        raise HTTPException(502, "We could not turn that recording into text. Please try again or type instead.") from exc


class Speak(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: str = Field(default="en", max_length=10)
    speaker: Literal["judge", "lawyer", "mascot"] = "mascot"


@router.post("/voice/speak", dependencies=[limit("tts", 120, 3600)])
def speak(body: Speak):
    key = _voice_key()
    try:
        reply = httpx.post("https://api.sarvam.ai/text-to-speech", headers={"api-subscription-key": key}, timeout=30,
                           json={"text": body.text, "target_language_code": CODES.get(body.language, "en-IN"), "speaker": SPEAKERS[body.speaker], "model": "bulbul:v3"})
        reply.raise_for_status()
        return file_response(base64.b64decode(reply.json()["audios"][0]), "speech.wav", "audio/wav", inline=True)
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as exc:
        log.warning("Speech failed: %s", type(exc).__name__)
        raise HTTPException(502, "Server voice failed.") from exc
