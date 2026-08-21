from fastapi import APIRouter, UploadFile, File, Form
from .utils.security import create_timeline_token, decode_timeline_token, strip_exif
from .utils.storage import upload_encrypted_file
from .utils.db import get_connection, init_db

router = APIRouter()

init_db()

RISK_KEYWORDS = [
    "hit", "hurt", "scared", "afraid", "abuse", "hospital",
    "threat", "threatened", "hiding", "unsafe", "beat", "assault"
]


@router.post("/intake")
async def intake(text: str = Form(...)):
    lower_text = text.lower()
    is_survivor_mode = any(keyword in lower_text for keyword in RISK_KEYWORDS)

    if not is_survivor_mode:
        return {"is_survivor_mode": False}

    token, timeline_id = create_timeline_token()
    return {
        "is_survivor_mode": True,
        "timeline_token": token,
        "timeline_id": timeline_id
    }


@router.post("/upload-photo")
async def upload_photo(
    token: str = Form(...),
    file: UploadFile = File(...),
    latitude: float = Form(None),
    longitude: float = Form(None)
):
    """
    Accepts evidence of any type — photo, video, audio, or document.
    EXIF stripping only applies to actual images; other file types
    are encrypted and stored as-is.
    """
    timeline_id = decode_timeline_token(token)

    raw_bytes = await file.read()

    is_image = file.content_type and file.content_type.startswith("image/")
    clean_bytes = strip_exif(raw_bytes) if is_image else raw_bytes

    extension = file.filename.split(".")[-1].lower() if "." in file.filename else "bin"
    file_url = upload_encrypted_file(clean_bytes, extension=extension)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO timeline_evidence (timeline_id, file_url, latitude, longitude, filename, content_type) VALUES (?, ?, ?, ?, ?, ?)",
        (timeline_id, file_url, latitude, longitude, file.filename, file.content_type)
    )
    conn.commit()
    conn.close()

    return {"status": "uploaded", "timeline_id": timeline_id, "file_type": file.content_type}