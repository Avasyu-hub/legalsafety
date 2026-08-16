"""Automatic case-proceed workflow router (Legal DNA -> Rights Radar -> Justice Router)."""

from fastapi import APIRouter, HTTPException, status

from app.models.case import CaseProceedResponse
from app.models.legal_dna import LegalDNAConfirmRequest
from app.services.confirmation import confirm_legal_dna
from app.services.rights_radar import evaluate_rights
from app.services.justice_router import route_case

router = APIRouter(prefix="/api/case", tags=["Case workflow"])


class CaseProceedRequest(LegalDNAConfirmRequest):
    """Extend the confirm payload with optional Justice Router user inputs.

    userInputs answers are passed directly to the Justice Router for second-pass
    scoring and LLM procedure generation.
    """

    userInputs: dict[str, str] = {}


@router.post(
    "/proceed",
    response_model=CaseProceedResponse,
    summary="Confirm a case, evaluate rights, and route to the best legal forum",
    description=(
        "The automatic path for a frontend after the user selects Go Ahead. "
        "Step 1: Legal DNA confirmation (LLM). "
        "Step 2: Rights Radar (deterministic). "
        "Step 3: Justice Router -- scores all applicable forums and, if all required "
        "inputs are present, calls the LLM to generate case-specific procedure steps. "
        "If Justice Router returns needsInput, surface those questions to the user and "
        "call /api/case/proceed again with userInputs answered. "
        "Output is NOT legal advice."
    ),
)
async def proceed_case(payload: CaseProceedRequest) -> CaseProceedResponse:
    """Orchestrate confirmation -> rights -> justice without duplicating any logic."""
    # ── Step 1: Legal DNA Confirmation ──────────────────────────────────────
    try:
        confirmed_case = await confirm_legal_dna(payload)
    except HTTPException as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=f"Legal DNA confirmation failed; downstream modules were not called: {exc.detail}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Legal DNA confirmation failed; downstream modules were not called.",
        ) from exc

    # ── Step 2: Rights Radar ─────────────────────────────────────────────────
    try:
        rights_analysis = evaluate_rights(confirmed_case)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Rights Radar analysis failed after successful case confirmation.",
        ) from exc

    # ── Step 3: Justice Router ───────────────────────────────────────────────
    try:
        justice_result = await route_case(
            case=confirmed_case,
            rights=rights_analysis,
            user_inputs=payload.userInputs,
        )
    except Exception as exc:
        # Justice Router failure is non-fatal: return partial result so the
        # user still gets confirmed case and rights.
        return CaseProceedResponse(
            confirmedCase=confirmed_case,
            rightsAnalysis=rights_analysis,
            justiceRoute=None,
            needsAdditionalInput=None,
        )

    needs_input: list[str] | None = (
        justice_result.needsInput if justice_result.needsInput else None
    )
    return CaseProceedResponse(
        confirmedCase=confirmed_case,
        rightsAnalysis=rights_analysis,
        justiceRoute=justice_result,
        needsAdditionalInput=needs_input,
    )
