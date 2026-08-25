from fastapi import APIRouter, UploadFile, File, Form
from .utils.security import decode_timeline_token
from .utils.db import get_connection
from .utils.nemotron import translate_medical_to_legal
from backend_utils.llm import ask_gemini_with_file
import shutil
import os
import uuid

router = APIRouter()

OCR_PROMPT = "Extract and transcribe all readable text from this document exactly as written, with no commentary."


@router.post("/health-bridge/intake")
async def health_bridge_intake(
    token: str = Form(...),
    file: UploadFile = File(...)
):
    """
    Phase 2 - Medical-to-Legal Translation.
    Accepts a doctor's report (PDF or image), OCRs it, then translates
    the medical findings into relevant legal statute language using Nemotron 3.
    """
    timeline_id = decode_timeline_token(token)

    ext = os.path.splitext(file.filename)[1]
    temp_path = f"temp_{uuid.uuid4().hex}{ext}"
    with open(temp_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        extracted_text = ask_gemini_with_file(temp_path, OCR_PROMPT)
        legal_statute = translate_medical_to_legal(extracted_text)
    finally:
        os.remove(temp_path)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO timeline_legal (timeline_id, legal_statute, source_text) VALUES (?, ?, ?)",
        (timeline_id, legal_statute, extracted_text)
    )
    conn.commit()
    conn.close()

    return {
        "status": "translated",
        "timeline_id": timeline_id,
        "legal_statute": legal_statute
    }