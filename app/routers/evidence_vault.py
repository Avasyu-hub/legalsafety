"""FastAPI router for Evidence Vault - file upload and management."""

import os
import shutil
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, status
from sqlalchemy import select

from app.models.database import Base, Evidence, Case
from app.services.database import engine, get_db
from backend_utils.llm import ask_gemini_with_file

router = APIRouter(prefix="/api/evidence-vault", tags=["Evidence Vault"])

UPLOAD_DIR = "./evidence_uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

OCR_PROMPT = """Extract all readable text from this legal document (PDF or image). 
Return a concise summary of the key facts found, including:
- Dates mentioned
- Monetary amounts (in INR)
- Party names (landlord, tenant, company, etc.)
- Property addresses
- Document type (rent agreement, bank statement, UPI receipt, notice, etc.)
- Any reference numbers or case numbers

Return ONLY the extracted summary as plain text, no JSON formatting."""


def get_file_extension(filename: str) -> str:
    """Get file extension including the dot."""
    return os.path.splitext(filename)[1].lower()


def is_allowed_file(filename: str) -> bool:
    """Check if file type is allowed (PDF or image)."""
    ext = get_file_extension(filename)
    return ext in [".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"]


@router.post("/upload")
async def upload_evidence(
    file: UploadFile = File(...),
    caseId: str = Form(...),
    claimType: Optional[str] = Form(None),
):
    """
    Upload evidence file for a case.
    
    Accepts multipart/form-data with:
    - file: PDF or image (PNG, JPG, JPEG, TIFF, BMP)
    - caseId: string (case ID from /api/case/execute)
    - claimType: optional string (e.g., 'deposit', 'vacate', 'lease')
    
    Returns: { evidenceId, filename, uploadedAt, extractedSummary }
    """
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No file provided",
        )
    
    if not is_allowed_file(file.filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File type not allowed. Please upload PDF or image (PNG, JPG, JPEG).",
        )
    
    # Verify case exists
    with get_db() as db:
        case = db.query(Case).filter(Case.id == caseId).first()
        if not case:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Case {caseId} not found",
            )
    
    ext = get_file_extension(file.filename)
    safe_filename = f"{uuid.uuid4().hex}{ext}"
    temp_path = os.path.join(UPLOAD_DIR, f"temp_{safe_filename}")
    final_path = os.path.join(UPLOAD_DIR, safe_filename)
    
    try:
        # Save to temp file first (same pattern as legallens.py)
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        file_size = os.path.getsize(temp_path)
        
        # Run OCR/extraction using Gemini (same as legallens.py)
        extracted_summary = ""
        extracted_text = ""
        try:
            extracted_text = ask_gemini_with_file(temp_path, OCR_PROMPT)
            extracted_summary = extracted_text.strip()
        except Exception as e:
            # OCR failed but file upload should still succeed
            extracted_summary = f"[OCR extraction failed: {str(e)}]"
        
        # Move temp file to final location
        shutil.move(temp_path, final_path)
        
        # Save to database
        evidence = Evidence(
            id=str(uuid.uuid4()),
            case_id=caseId,
            filename=safe_filename,
            original_filename=file.filename,
            file_path=final_path,
            file_size=file_size,
            mime_type=file.content_type or "application/octet-stream",
            extracted_text=extracted_text if extracted_text else None,
            extracted_summary=extracted_summary if extracted_summary else None,
            uploaded_at=datetime.now(timezone.utc),
            claim_type=claimType,
        )
        
        with get_db() as db:
            db.add(evidence)
            db.commit()
            db.refresh(evidence)
        
        return {
            "evidenceId": evidence.id,
            "filename": evidence.original_filename,
            "uploadedAt": evidence.uploaded_at.isoformat(),
            "extractedSummary": evidence.extracted_summary,
        }
        
    except Exception as e:
        # Cleanup temp file on error
        if os.path.exists(temp_path):
            os.remove(temp_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}",
        )


@router.get("/{case_id}/list")
async def list_evidence(case_id: str):
    """
    List all evidence items for a given case ID.
    
    Returns: { evidence: [...] }
    """
    # Verify case exists
    with get_db() as db:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Case {case_id} not found",
            )
        
        evidence_items = db.query(Evidence).filter(Evidence.case_id == case_id).order_by(Evidence.uploaded_at.desc()).all()
        
        return {
            "evidence": [item.to_dict() for item in evidence_items]
        }