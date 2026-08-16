"""Service layer for Case Execution Mode & Compiler."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from app.models.database import Case
from app.models.case_execution import (
    CaseBase,
    CaseCompileRequest,
    CaseCreate,
    CaseDashboardResponse,
    CaseStatus,
    CaseUpdateRequest,
    StatusHistoryEntry,
)
from app.services.database import get_db


# ──────────────────────────────────────────────────────────────────────────────
# Calculation Logic
# ──────────────────────────────────────────────────────────────────────────────

def calculate_evidence_strength(
    confirmed_case: dict[str, Any],
    rights_analysis: dict[str, Any],
    justice_route: dict[str, Any] | None,
    user_evidence: list[str] | None = None,
) -> float:
    """
    Calculate evidence strength 0-100.
    
    Components:
    - Missing data penalty: each missing item reduces score (max 40 pts base)
    - Green rights bonus: each green right adds points (max 30 pts)
    - Procedure steps presence: having steps adds points (max 20 pts)
    - User-added evidence: each piece adds points (max 10 pts)
    """
    score = 0.0
    
    # Base from missing data (fewer missing = higher base)
    missing_data = confirmed_case.get("missingData", [])
    missing_count = len(missing_data)
    # 0 missing = 40, 1 = 30, 2 = 20, 3 = 10, 4+ = 0
    score += max(0, 40 - missing_count * 10)
    
    # Green rights bonus
    rights = rights_analysis.get("rights", [])
    green_count = sum(1 for r in rights if r.get("category") == "green")
    # Each green right = 7.5 pts, max 4 rights = 30
    score += min(30, green_count * 7.5)
    
    # Procedure steps presence
    if justice_route and justice_route.get("procedureSteps"):
        steps = justice_route["procedureSteps"]
        if len(steps) > 0:
            score += 20  # Has actionable procedure
    
    # User-added evidence
    if user_evidence:
        score += min(10, len(user_evidence) * 2.5)
    
    return min(100, max(0, round(score, 1)))


def calculate_resolution_readiness(
    evidence_strength: float,
    justice_route: dict[str, Any] | None,
    status: str,
    procedure_steps_completed: int = 0,
) -> float:
    """
    Calculate resolution readiness 0-100.
    
    Components (weighted):
    - Evidence strength: 40%
    - Procedure progress: 40% (steps completed / total steps)
    - Status: 20% (active=20, awaiting_response=50, resolved=100)
    
    Special case: if status is RESOLVED, readiness is 100.
    """
    # Special case: resolved cases are 100% ready
    if status == CaseStatus.RESOLVED:
        return 100.0
    
    # Procedure progress
    total_steps = 0
    if justice_route and justice_route.get("procedureSteps"):
        total_steps = len(justice_route["procedureSteps"])
    
    if total_steps > 0:
        progress = procedure_steps_completed / total_steps
        procedure_score = progress * 100
    else:
        procedure_score = 0
    
    # Status score
    status_scores = {
        CaseStatus.ACTIVE: 20,
        CaseStatus.AWAITING_RESPONSE: 50,
        CaseStatus.RESOLVED: 100,
    }
    status_score = status_scores.get(status, 20)
    
    # Weighted combination
    readiness = (
        evidence_strength * 0.40 +
        procedure_score * 0.40 +
        status_score * 0.20
    )
    
    return min(100, max(0, round(readiness, 1)))


def determine_current_action(
    justice_route: dict[str, Any] | None,
    procedure_steps_completed: int,
    status: str,
) -> str:
    """Determine the current action needed based on procedure steps and status."""
    if status == CaseStatus.RESOLVED:
        return "Case resolved. No further action needed."
    
    if not justice_route or not justice_route.get("procedureSteps"):
        return "No procedure steps available. Awaiting Justice Router analysis."
    
    steps = justice_route["procedureSteps"]
    if procedure_steps_completed >= len(steps):
        return "All procedure steps completed. Awaiting outcome."
    
    next_step = steps[procedure_steps_completed]
    action = next_step.get("action", "")
    duration = next_step.get("expectedDuration")
    if duration:
        return f"Step {next_step.get('stepNumber', procedure_steps_completed + 1)}: {action} (est. {duration})"
    return f"Step {next_step.get('stepNumber', procedure_steps_completed + 1)}: {action}"


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────

def create_case_from_proceed(case_data: dict[str, Any]) -> CaseDashboardResponse:
    """Create a new case from /api/case/proceed output (dict)."""
    with get_db() as db:
        confirmed_case = case_data.get("confirmedCase", {})
        rights_analysis = case_data.get("rightsAnalysis", {})
        justice_route = case_data.get("justiceRoute")
        
        # Calculate initial scores
        evidence_strength = calculate_evidence_strength(
            confirmed_case,
            rights_analysis,
            justice_route,
        )
        
        # Count completed steps (0 for new case)
        procedure_steps_completed = 0
        
        resolution_readiness = calculate_resolution_readiness(
            evidence_strength,
            justice_route,
            CaseStatus.ACTIVE,
            procedure_steps_completed,
        )
        
        current_action = determine_current_action(
            justice_route,
            procedure_steps_completed,
            CaseStatus.ACTIVE,
        )
        
        # Create status history entry
        status_history = [
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": CaseStatus.ACTIVE,
                "note": "Case created from Legal DNA → Rights Radar → Justice Router pipeline",
            }
        ]
        
        # Create DB record
        case = Case(
            id=str(uuid.uuid4()),
            confirmed_case=confirmed_case,
            rights_analysis=rights_analysis,
            justice_route=justice_route,
            evidence_strength=evidence_strength,
            current_action_needed=current_action,
            resolution_readiness=resolution_readiness,
            status=CaseStatus.ACTIVE,
            status_history=status_history,
        )
        db.add(case)
        db.commit()
        db.refresh(case)
        
        return _build_dashboard_response(case, procedure_steps_completed)


def create_case_from_compile(request: dict[str, Any]) -> CaseDashboardResponse:
    """Create a case from manual compilation input (lower confidence)."""
    with get_db() as db:
        # Build minimal confirmedCase structure
        confirmed_case = {
            "disputeType": request.get("disputeType", ""),
            "disputeTypeConfidence": "medium",
            "claimant": "the complainant",
            "claimantConfidence": "medium",
            "respondent": "Unknown",
            "respondentConfidence": "low",
            "amount": None,
            "amountConfidence": "low",
            "keyEvents": [],
            "currentStatus": request.get("summary", ""),
            "currentStatusConfidence": "medium",
            "missingData": ["Respondent identity", "Transaction amount", "Key event dates"],
            "detectedLanguage": "en",
            "transcribedText": None,
            "confirmed": False,
            "source": "manual_compile",
        }
        
        # Build minimal rightsAnalysis
        rights_identified = request.get("rightsIdentified") or []
        rights_analysis = {
            "rights": [
                {"name": r, "category": "yellow", "explanation": "User-declared right; not AI-verified", "relevantLaw": None}
                for r in rights_identified
            ],
            "uncertaintyFlags": ["All rights are user-declared and not verified by Rights Radar"],
        }
        
        # Build minimal justiceRoute
        justice_route = None
        route_chosen = request.get("routeChosen")
        if route_chosen:
            justice_route = {
                "routes": [],
                "recommendedRoute": route_chosen,
                "procedureSteps": [],
                "needsInput": ["Manual compilation - procedure steps not generated"],
            }
        
        # User evidence
        user_evidence = request.get("evidence") or []
        
        evidence_strength = calculate_evidence_strength(
            confirmed_case,
            rights_analysis,
            justice_route,
            user_evidence,
        )
        
        resolution_readiness = calculate_resolution_readiness(
            evidence_strength,
            justice_route,
            CaseStatus.ACTIVE,
            0,
        )
        
        current_action = "Manually compiled case. Consider running full pipeline for AI-verified analysis."
        
        status_history = [
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "status": CaseStatus.ACTIVE,
                "note": "Case created via manual compilation",
            }
        ]
        
        case = Case(
            id=str(uuid.uuid4()),
            confirmed_case=confirmed_case,
            rights_analysis=rights_analysis,
            justice_route=justice_route,
            evidence_strength=evidence_strength,
            current_action_needed=current_action,
            resolution_readiness=resolution_readiness,
            status=CaseStatus.ACTIVE,
            status_history=status_history,
        )
        db.add(case)
        db.commit()
        db.refresh(case)
        
        return _build_dashboard_response(case, 0)


def get_case_dashboard(case_id: str) -> CaseDashboardResponse | None:
    """Fetch dashboard data for a case."""
    with get_db() as db:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            return None
        
        # Count completed steps from status history
        procedure_steps_completed = _count_completed_steps(case)
        
        return _build_dashboard_response(case, procedure_steps_completed)


def update_case(case_id: str, request: dict[str, Any]) -> CaseDashboardResponse | None:
    """Update a case with progress note, optional status change, optional new evidence."""
    with get_db() as db:
        case = db.query(Case).filter(Case.id == case_id).first()
        if not case:
            return None
        
        # Count completed steps before update
        procedure_steps_completed = _count_completed_steps(case)
        
        # Add to status history
        new_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": request.get("newStatus") or case.status,
            "note": request.get("note"),
        }
        
        case.status_history = case.status_history + [new_entry]
        
        # Update status if provided
        if request.get("newStatus"):
            case.status = request["newStatus"]
        
        # Update evidence strength if new evidence added
        if request.get("evidenceAdded"):
            # Recalculate with new evidence
            case.evidence_strength = calculate_evidence_strength(
                case.confirmed_case,
                case.rights_analysis,
                case.justice_route,
                request["evidenceAdded"],
            )
        
        # Recalculate completion count (may have advanced)
        procedure_steps_completed = _count_completed_steps(case)
        
        # Recalculate readiness
        case.resolution_readiness = calculate_resolution_readiness(
            case.evidence_strength,
            case.justice_route,
            case.status,
            procedure_steps_completed,
        )
        
        # Update current action
        case.current_action_needed = determine_current_action(
            case.justice_route,
            procedure_steps_completed,
            case.status,
        )
        
        case.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(case)
        
        return _build_dashboard_response(case, procedure_steps_completed)


def _count_completed_steps(case: Case) -> int:
    """Estimate completed steps from status history notes."""
    # Simple heuristic: count history entries that mention "completed" or "done" or "submitted"
    completed = 0
    for entry in case.status_history:
        note = (entry.get("note") or "").lower()
        if any(kw in note for kw in ["completed", "done", "submitted", "filed", "received"]):
            completed += 1
    # Cap at total steps
    if case.justice_route and case.justice_route.get("procedureSteps"):
        max_steps = len(case.justice_route["procedureSteps"])
        completed = min(completed, max_steps)
    return completed


def _build_dashboard_response(case: Case, procedure_steps_completed: int) -> CaseDashboardResponse:
    """Build the dashboard response from a Case ORM object."""
    confirmed = case.confirmed_case or {}
    rights = case.rights_analysis or {}
    justice = case.justice_route or {}
    
    # Rights summary counts
    rights_list = rights.get("rights", [])
    rights_summary = {
        "green": sum(1 for r in rights_list if r.get("category") == "green"),
        "yellow": sum(1 for r in rights_list if r.get("category") == "yellow"),
        "red": sum(1 for r in rights_list if r.get("category") == "red"),
    }
    
    procedure_steps_total = 0
    if justice.get("procedureSteps"):
        procedure_steps_total = len(justice["procedureSteps"])
    
    # Convert status history entries to StatusHistoryEntry models
    status_history = []
    for entry in case.status_history:
        try:
            ts = entry.get("timestamp")
            if isinstance(ts, str):
                ts = datetime.fromisoformat(ts)
            status_history.append(StatusHistoryEntry(
                timestamp=ts,
                status=entry.get("status", ""),
                note=entry.get("note"),
            ))
        except Exception:
            # Skip invalid entries
            pass
    
    return CaseDashboardResponse(
        id=uuid.UUID(case.id),
        createdAt=case.created_at,
        updatedAt=case.updated_at,
        disputeType=confirmed.get("disputeType", "Unknown"),
        claimant=confirmed.get("claimant", "Unknown"),
        respondent=confirmed.get("respondent", "Unknown"),
        amount=confirmed.get("amount"),
        rightsSummary=rights_summary,
        recommendedRoute=justice.get("recommendedRoute"),
        evidenceStrength=case.evidence_strength,
        resolutionReadiness=case.resolution_readiness,
        currentActionNeeded=case.current_action_needed,
        status=case.status,
        statusHistory=status_history,
        procedureStepsTotal=procedure_steps_total,
        procedureStepsCompleted=procedure_steps_completed,
    )