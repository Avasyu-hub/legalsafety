from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import Response
from .utils.security import decode_timeline_token
from .utils.storage import download_decrypted_file
from .utils.db import get_connection

router = APIRouter()


@router.post("/vault/list")
async def vault_list(token: str = Form(...)):
    """
    Lets the user see everything they've saved to their private encrypted
    vault ('save to drive' option) — no lawyer involved, self-access only.
    """
    timeline_id = decode_timeline_token(token)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, latitude, longitude, created_at FROM timeline_evidence WHERE timeline_id = ?",
        (timeline_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    return {
        "vault_items": [
            {
                "id": row["id"],
                "uploaded_at": row["created_at"],
                "latitude": row["latitude"],
                "longitude": row["longitude"]
            }
            for row in rows
        ]
    }


@router.post("/vault/download")
async def vault_download(token: str = Form(...), evidence_id: int = Form(...)):
    """
    Lets the user retrieve one of their own saved files.
    Only works with the same token/timeline_id that uploaded it —
    another user's token can never access someone else's vault.
    """
    timeline_id = decode_timeline_token(token)

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT file_url, filename, content_type FROM timeline_evidence WHERE id = ? AND timeline_id = ?",
        (evidence_id, timeline_id)
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="File not found in your vault")

    file_bytes = download_decrypted_file(row["file_url"])
    media_type = row["content_type"] or "application/octet-stream"
    filename = row["filename"] or "vault_file"

    return Response(
        content=file_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )