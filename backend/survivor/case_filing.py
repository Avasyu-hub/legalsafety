from fastapi import APIRouter, Form, HTTPException
from .utils.db import get_connection

router = APIRouter()


@router.post("/file-case")
async def file_case(
    lawyer_id: int = Form(...),
    timeline_id: str = Form(...),
    case_summary: str = Form(...)
):
    """
    Files a case on behalf of the victim.
    Can ONLY be called by a lawyer who is actually linked to this
    timeline_id — the victim has no direct access to this endpoint.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Verify this lawyer is actually connected to this timeline_id
    cursor.execute(
        "SELECT * FROM timeline_lawyer_link WHERE timeline_id = ? AND lawyer_id = ?",
        (timeline_id, lawyer_id)
    )
    link = cursor.fetchone()

    if not link:
        conn.close()
        raise HTTPException(
            status_code=403,
            detail="Only a lawyer connected to this case can file it."
        )

    # Mark the case as filed
    cursor.execute(
        "UPDATE timeline_lawyer_link SET status = ? WHERE timeline_id = ? AND lawyer_id = ?",
        ("case_filed", timeline_id, lawyer_id)
    )
    conn.commit()
    conn.close()

    return {
        "status": "case_filed",
        "timeline_id": timeline_id,
        "lawyer_id": lawyer_id,
        "case_summary": case_summary
    }