"""FastAPI router for Case Execution Mode & Compiler."""

from fastapi import APIRouter, HTTPException, status

from app.models.case_execution import (
    CaseCompileRequest,
    CaseCompileResponse,
    CaseDashboardResponse,
    CaseExecuteResponse,
    CaseUpdateRequest,
    CaseUpdateResponse,
)
from app.services.case_execution import (
    create_case_from_compile,
    create_case_from_proceed,
    get_case_dashboard,
    update_case,
)

router = APIRouter(prefix="/api/case", tags=["Case Execution"])


@router.post(
    "/execute",
    response_model=CaseExecuteResponse,
    summary="Enter Case Execution Mode from a completed /proceed result",
    description=(
        "Takes the full output from /api/case/proceed and creates a persistent "
        "case record with an execution dashboard. Calculates initial evidence "
        "strength and resolution readiness."
    ),
)
async def execute_case(payload: dict) -> CaseExecuteResponse:
    """Create a case from the full pipeline output."""
    dashboard = create_case_from_proceed(payload)
    
    return CaseExecuteResponse(
        caseId=dashboard.id,
        message="Case created in Execution Mode. Dashboard ready.",
        dashboard=dashboard,
    )


@router.get(
    "/{case_id}/dashboard",
    response_model=CaseDashboardResponse,
    summary="Get the current execution dashboard for a case",
    description="Returns the full current state of a case including computed metrics and history.",
)
async def dashboard_case(case_id: str) -> CaseDashboardResponse:
    """Fetch dashboard for a case."""
    dashboard = get_case_dashboard(case_id)
    if not dashboard:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )
    return dashboard


@router.post(
    "/{case_id}/update",
    response_model=CaseUpdateResponse,
    summary="Report progress on a case",
    description=(
        "Records a progress update (note), optionally changes status, "
        "and optionally adds new evidence. Recalculates all metrics and "
        "advances the current action needed."
    ),
)
async def update_case_progress(case_id: str, payload: CaseUpdateRequest) -> CaseUpdateResponse:
    """Update case with progress note."""
    # Convert to dict for service
    update_data = {
        "note": payload.note,
        "newStatus": payload.newStatus,
        "evidenceAdded": payload.evidenceAdded,
    }
    dashboard = update_case(case_id, update_data)
    if not dashboard:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found",
        )
    
    return CaseUpdateResponse(
        caseId=dashboard.id,
        message="Case updated. Metrics recalculated.",
        dashboard=dashboard,
    )


@router.post(
    "/compile",
    response_model=CaseCompileResponse,
    summary="Manually compile a case without the full pipeline",
    description=(
        "Creates a case directly from user-declared information. "
        "Use when you already know the dispute type, rights, and route. "
        "Confidence is lower than the full AI pipeline."
    ),
)
async def compile_case(payload: CaseCompileRequest) -> CaseCompileResponse:
    """Create a case from manual input."""
    # Convert to dict for service
    compile_data = {
        "disputeType": payload.disputeType,
        "summary": payload.summary,
        "rightsIdentified": payload.rightsIdentified,
        "routeChosen": payload.routeChosen,
        "evidence": payload.evidence,
    }
    dashboard = create_case_from_compile(compile_data)
    
    return CaseCompileResponse(
        caseId=dashboard.id,
        message="Case compiled from manual input. Consider running full pipeline for AI-verified analysis.",
        dashboard=dashboard,
    )