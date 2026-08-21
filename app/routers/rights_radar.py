"""FastAPI router for the Rights Radar module."""

from fastapi import APIRouter, HTTPException, status

from app.models.rights_radar import RightsRadarRequest, RightsRadarResponse
from app.services.rights_radar import evaluate_rights

router = APIRouter(prefix="/api/rights-radar", tags=["Rights Radar"])


@router.post(
    "",
    response_model=RightsRadarResponse,
    summary="Evaluate applicable legal rights for a confirmed case",
    description=(
        "Accepts a confirmed Legal DNA record and evaluates the user''s potential Indian legal rights "
        "against it. Each right is categorised as green (applicable), yellow (conditional), or "
        "red (limitation / bar). Uncertainty flags are returned for low-confidence fields and "
        "missing data. This endpoint does NOT make LLM calls -- all evaluation is rule-based "
        "against a structured knowledge base that can be swapped for a real one later. "
        "Output is NOT legal advice."
    ),
)
async def rights_radar(payload: RightsRadarRequest) -> RightsRadarResponse:
    if not payload.confirmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "The Legal DNA record must be confirmed (confirmed=true) before rights can be "
                "evaluated. Use the /api/legal-dna/confirm endpoint first."
            ),
        )
    return evaluate_rights(payload)
