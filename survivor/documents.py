from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from .utils.security import decode_timeline_token, strip_exif
from .utils.storage import upload_encrypted_file
from .utils.db import get_connection
from .utils.legal_map import translate_medical_to_legal
from backend_utils.llm import ask_gemini_with_file
import tempfile
import os

router = APIRouter()

# Only these file types are currently supported for medical document OCR.
# Expand this list later if the team wants broader format support.
ALLOWED_MEDICAL_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}


@router.post("/request-document")
async def request_document(
    lawyer_id: int = Form(...),
    timeline_id: str = Form(...),
    document_description: str = Form(...)
):
    """
    Called by a lawyer to request a specific document/photo from the victim.
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO document_requests (timeline_id, requested_by_lawyer_id, document_description) VALUES (?, ?, ?)",
        (timeline_id, lawyer_id, document_description)
    )
    conn.commit()
    conn.close()

    return {"status": "requested", "document_description": document_description}


@router.post("/my-requests")
async def my_requests(token: str = Form(...)):
    """
    Called by the victim's app to see what documents have been requested.
    """
    timeline_id = decode_timeline_token(token)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM document_requests WHERE timeline_id = ? AND fulfilled = 0",
        (timeline_id,)
    )
    requests = cursor.fetchall()
    conn.close()

    return {
        "pending_requests": [
            {
                "id": r["id"],
                "document_description": r["document_description"],
                "created_at": r["created_at"]
            }
            for r in requests
        ]
    }


@router.post("/fulfill-request")
async def fulfill_request(
    token: str = Form(...),
    request_id: int = Form(...),
    is_medical_document: bool = Form(False),
    file: UploadFile = File(...)
):
    """
    Victim uploads a file in response to a specific document request.
    If is_medical_document is True, also runs OCR + Nemotron legal translation.
    """
    timeline_id = decode_timeline_token(token)

    extension = file.filename.split(".")[-1].lower() if "." in file.filename else ""

    # Validate file type BEFORE doing any processing, if it's a medical document
    if is_medical_document and extension not in ALLOWED_MEDICAL_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '.{extension}' for medical documents. "
                   f"Please upload a PDF, PNG, or JPG file only."
        )

    raw_bytes = await file.read()
    is_image = file.content_type and file.content_type.startswith("image/")
    clean_bytes = strip_exif(raw_bytes) if is_image else raw_bytes

    file_url = upload_encrypted_file(clean_bytes, extension=extension or "bin")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO timeline_evidence (timeline_id, file_url) VALUES (?, ?)",
        (timeline_id, file_url)
    )

    cursor.execute(
        "UPDATE document_requests SET fulfilled = 1 WHERE id = ? AND timeline_id = ?",
        (request_id, timeline_id)
    )

    legal_translation = None
    processing_error = None

    if is_medical_document:
        with tempfile.NamedTemporaryFile(delete=False, suffix=f".{extension}") as tmp:
            tmp.write(raw_bytes)
            tmp_path = tmp.name

        try:
            extracted_text = ask_gemini_with_file(
                tmp_path,
                "Extract all readable text from this medical document exactly as written."
            )

            if not extracted_text or not extracted_text.strip():
                processing_error = "Could not read any text from this document. It may be blank, corrupted, or unreadable."
            else:
                legal_translation = translate_medical_to_legal(extracted_text)
                cursor.execute(
                    "INSERT INTO timeline_legal (timeline_id, legal_statute, source_text) VALUES (?, ?, ?)",
                    (timeline_id, legal_translation, extracted_text)
                )
        except Exception as e:
            # File was still saved and encrypted successfully above —
            # we only failed at the OCR/translation step, not the upload itself.
            processing_error = "Could not process this document for legal translation. The file was still saved securely."
        finally:
            os.remove(tmp_path)

    conn.commit()
    conn.close()

    response = {"status": "uploaded", "request_id": request_id}
    if legal_translation:
        response["legal_translation"] = legal_translation
    if processing_error:
        response["warning"] = processing_error

    return response