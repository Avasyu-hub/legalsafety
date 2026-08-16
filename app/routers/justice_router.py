"""FastAPI router for the standalone Justice Router endpoint."""

from fastapi import APIRouter

from app.models.justice_router import JusticeRouterRequest, JusticeRouterResponse
from app.services.justice_router import route_case

router = APIRouter(prefix="/api/justice-router", tags=["Justice Router"])


@router.post(
    "",
    response_model=JusticeRouterResponse,
    summary="Map a confirmed case to the best legal forum and generate procedure steps",
    description=(
        "Accepts a confirmed Legal DNA record and its Rights Radar analysis. "
        "Returns scored legal forums, a recommended route, and (on a complete pass) "
        "LLM-generated case-specific procedure steps. "
        "If needsInput is non-empty in the response, surface those questions to the user "
        "and call this endpoint again with userInputs filled. "
        "All forum scoring is deterministic rule-based. "
        "Procedure steps are generated via LLM and are NOT legal advice."
    ),
)
async def justice_router(payload: JusticeRouterRequest) -> JusticeRouterResponse:
    return await route_case(
        case=payload.confirmedCase,
        rights=payload.rightsAnalysis,
        user_inputs=payload.userInputs,
    )
