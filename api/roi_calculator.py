from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from models.schemas import (
    ROIAnalyzeRequest,
    ROIAnalyzeWithDocumentRequest,
    ROIAnalyzeResponse,
)
from services.cost_engine import CostBenefitEngine
from services.document_extractor import DocumentExtractor
from services.recommendation import RecommendationService, DISCLAIMER

router = APIRouter(prefix="/roi-calculator", tags=["roi-calculator"])

cost_engine = CostBenefitEngine()
document_extractor = DocumentExtractor()
recommendation_service = RecommendationService()


@router.post("/analyze", response_model=ROIAnalyzeResponse)
async def analyze_roi(request: ROIAnalyzeRequest) -> ROIAnalyzeResponse:
    routes = cost_engine.analyze(request)
    recommendation, reasoning = await recommendation_service.get_recommendation(request, routes)
    return ROIAnalyzeResponse(
        routes=routes,
        recommendation=recommendation,
        recommendationReasoning=reasoning,
        disclaimer=DISCLAIMER,
    )


@router.post("/analyze-with-document", response_model=ROIAnalyzeResponse)
async def analyze_roi_with_document(
    file: UploadFile = File(..., description="PDF or image document with fee information"),
    claimValue: float = Form(..., gt=0, description="Claim value in INR"),
    disputeType: str = Form(..., description="Type of legal dispute"),
    caseDescription: str = Form(..., min_length=10, max_length=5000, description="Brief description of the case"),
    hasStrongEvidence: bool = Form(..., description="Whether you have strong documentary evidence"),
    urgency: str = Form(..., description="Urgency of resolution"),
    state: str = Form(..., min_length=1, max_length=50, description="Indian state where case would be filed"),
    caseComplexity: str = Form(..., description="Complexity of the case"),
) -> ROIAnalyzeResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    allowed_extensions = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp"}
    file_ext = "." + file.filename.lower().split(".")[-1]
    if file_ext not in allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Unsupported file type. Allowed: {', '.join(allowed_extensions)}")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file uploaded")

    try:
        extraction_result = await document_extractor.process_document(content, file.filename)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process document: {str(e)}")

    request = ROIAnalyzeWithDocumentRequest(
        claimValue=claimValue,
        disputeType=disputeType,
        caseDescription=caseDescription,
        hasStrongEvidence=hasStrongEvidence,
        urgency=urgency,
        state=state,
        caseComplexity=caseComplexity,
    )

    routes = cost_engine.analyze(request, document_fees=extraction_result.extracted_fees)
    recommendation, reasoning = await recommendation_service.get_recommendation(request, routes)

    return ROIAnalyzeResponse(
        routes=routes,
        recommendation=recommendation,
        recommendationReasoning=reasoning,
        disclaimer=DISCLAIMER,
    )