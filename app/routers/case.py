"""Automatic case-proceed workflow router."""

from fastapi import APIRouter, HTTPException, status

from app.models.case import CaseProceedResponse
from app.models.legal_dna import LegalDNAConfirmRequest
from app.services.confirmation import confirm_legal_dna
from app.services.rights_radar import evaluate_rights

router = APIRouter(prefix="/api/case", tags=["Case workflow"])


@router.post(
    "/proceed",
    response_model=CaseProceedResponse,
    summary="Automatically confirm a case and evaluate rights",
    description=(
        "The automatic path for a frontend after the user selects Go Ahead. Accepts the same "
        "payload as /api/legal-dna/confirm, first runs Legal DNA confirmation, then sends that "
        "exact confirmed case to Rights Radar. Returns both outputs together. Rights Radar is not "
        "called if confirmation fails."
    ),
)
async def proceed_case(payload: LegalDNAConfirmRequest) -> CaseProceedResponse:
    """Orchestrate the existing confirmation and rights functions without duplicating either."""
    try:
        confirmed_case = await confirm_legal_dna(payload)
    except HTTPException as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=f"Legal DNA confirmation failed; Rights Radar was not called: {exc.detail}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Legal DNA confirmation failed; Rights Radar was not called.",
        ) from exc

    try:
        rights_analysis = evaluate_rights(confirmed_case)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Rights Radar analysis failed after successful case confirmation.",
        ) from exc

    return CaseProceedResponse(confirmedCase=confirmed_case, rightsAnalysis=rights_analysis)
