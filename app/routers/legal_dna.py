from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status

from app.models.legal_dna import ConfirmedLegalDNAResponse, Language, LegalDNAConfirmRequest, LegalDNAResponse, TextLegalDNARequest
from app.services.confirmation import confirm_legal_dna
from app.services.extraction import extract_legal_dna
from app.services.stt import transcribe_audio

router = APIRouter(prefix="/api/legal-dna", tags=["Legal DNA"])

SUPPORTED_EXTENSIONS = {".wav", ".mp3", ".aac", ".aiff", ".ogg", ".opus", ".flac", ".mp4", ".m4a", ".amr", ".wma", ".webm"}
MAX_AUDIO_BYTES = 25 * 1024 * 1024


@router.post("/text", response_model=LegalDNAResponse)
async def legal_dna_from_text(payload: TextLegalDNARequest) -> LegalDNAResponse:
    return await extract_legal_dna(payload.userStory, payload.language)


@router.post(
    "/confirm",
    response_model=ConfirmedLegalDNAResponse,
    summary="Confirm and enrich an extracted Legal DNA record",
    description=(
        "Accepts the complete LegalDNAResponse returned by extraction plus answers keyed by its "
        "missingData questions. The LLM merges supported answers into the structured case and their "
        "resolved questions are removed from missingData. The response is marked confirmed and is "
        "ready to pass unchanged to the Rights Radar module."
    ),
)
async def confirm_extracted_legal_dna(payload: LegalDNAConfirmRequest) -> ConfirmedLegalDNAResponse:
    return await confirm_legal_dna(payload)


@router.post("/voice", response_model=LegalDNAResponse)
async def legal_dna_from_voice(
    audio: UploadFile = File(..., description="Audio clip of up to 30 seconds"),
    language: Language = Form(...),
) -> LegalDNAResponse:
    suffix = Path(audio.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=f"Unsupported audio format. Use one of: {', '.join(sorted(SUPPORTED_EXTENSIONS))}")
    content = await audio.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Audio file is empty")
    if len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Audio file exceeds the 25 MB upload limit")
    transcript = await transcribe_audio(audio.filename or f"audio{suffix}", content, audio.content_type, language)
    return await extract_legal_dna(transcript, language, transcribed_text=transcript)
