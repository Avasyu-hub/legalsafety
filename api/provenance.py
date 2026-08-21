import hashlib
from io import BytesIO

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pypdf import PdfReader

from services.nemotron import nemotron_client, ProvenanceResponse

router = APIRouter(prefix="/provenance", tags=["provenance"])


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def extract_text_from_pdf(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    text_parts = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            text_parts.append(text)
    return "\n\n".join(text_parts)


@router.post("/extract")
async def extract_provenance(
    file: UploadFile = File(..., description="PDF file to analyze"),
    query: str = Form(..., description="Query to answer from the document"),
) -> dict:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="File must be a PDF")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file uploaded")

    sha256_hash = compute_sha256(content)

    try:
        document_text = extract_text_from_pdf(content)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to extract text from PDF: {str(e)}")

    if not document_text.strip():
        raise HTTPException(status_code=400, detail="No text could be extracted from the PDF")

    try:
        provenance_result: ProvenanceResponse = await nemotron_client.extract_provenance(
            document_text=document_text,
            query=query,
        )
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Nemotron API error: {str(e)}")

    return {
        "filename": file.filename,
        "sha256_hash": sha256_hash,
        "provenance": provenance_result.model_dump(),
    }