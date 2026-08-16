"""Tests for Case Execution Mode & Compiler module."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.main import app
from app.models.case_execution import CaseStatus, CaseUpdateRequest
from app.models.database import Case
from app.services.database import SessionLocal, init_db, engine
from app.services.case_execution import (
    calculate_evidence_strength,
    calculate_resolution_readiness,
    determine_current_action,
    create_case_from_compile,
    create_case_from_proceed,
    get_case_dashboard,
    update_case,
)

client = TestClient(app)


# ──────────────────────────────────────────────────────────────────────────────
# Test fixtures
# ──────────────────────────────────────────────────────────────────────────────

INSTAGRAM_PROCEED_OUTPUT = {
    "confirmedCase": {
        "disputeType": "online purchase fraud",
        "disputeTypeConfidence": "high",
        "claimant": "the complainant",
        "claimantConfidence": "high",
        "respondent": "@instagram_seller",
        "respondentConfidence": "medium",
        "amount": 8000.0,
        "amountConfidence": "high",
        "keyEvents": [
            {"date": "2024-01-10", "description": "Paid Rs.8000 via UPI for Instagram product.", "confidence": "high"},
            {"date": "2024-01-11", "description": "Seller blocked complainant; product not delivered.", "confidence": "high"},
        ],
        "currentStatus": "Payment made; seller blocked; product not received.",
        "currentStatusConfidence": "high",
        "missingData": [],
        "detectedLanguage": "en",
        "transcribedText": None,
        "confirmed": True,
    },
    "rightsAnalysis": {
        "rights": [
            {"name": "Right to File a Consumer Complaint", "category": "green", "explanation": "Applies.", "relevantLaw": "Consumer Protection Act, 2019"},
            {"name": "Right to File FIR for Cheating / Fraud", "category": "green", "explanation": "Applies.", "relevantLaw": "BNS 2023 S.316"},
            {"name": "Cybercrime Complaint (Online Financial Fraud)", "category": "green", "explanation": "Applies.", "relevantLaw": "IT Act 2000"},
            {"name": "UPI / Payment Grievance via RBI Ombudsman", "category": "yellow", "explanation": "Conditional.", "relevantLaw": None},
        ],
        "uncertaintyFlags": ["Pattern-matching only; not legal advice."],
    },
    "justiceRoute": {
        "routes": [
            {
                "forumName": "National Cybercrime Reporting Portal (cybercrime.gov.in)",
                "description": "Online portal...",
                "costScore": 5, "timeScore": 4, "riskScore": 5, "effortScore": 5, "evidenceScore": 4,
                "overallScore": 85,
            },
            {
                "forumName": "District Consumer Disputes Redressal Commission",
                "description": "Consumer forum...",
                "costScore": 4, "timeScore": 2, "riskScore": 4, "effortScore": 3, "evidenceScore": 4,
                "overallScore": 78,
            },
            {
                "forumName": "Police Station - FIR (BNS Section 316 - Cheating)",
                "description": "FIR...",
                "costScore": 5, "timeScore": 3, "riskScore": 3, "effortScore": 3, "evidenceScore": 4,
                "overallScore": 72,
            },
        ],
        "recommendedRoute": "National Cybercrime Reporting Portal (cybercrime.gov.in)",
        "procedureSteps": [
            {"stepNumber": 1, "action": "Visit cybercrime.gov.in and click Report Other Cyber Crime.", "expectedDuration": "15 minutes"},
            {"stepNumber": 2, "action": "Fill in the complaint form with UPI transaction ID and seller details.", "expectedDuration": "20 minutes"},
            {"stepNumber": 3, "action": "Submit and note the complaint reference number for follow-up.", "expectedDuration": "5 minutes"},
        ],
        "needsInput": None,
    },
    "needsAdditionalInput": None,
}

COMPILE_INPUT = {
    "disputeType": "landlord-tenant dispute",
    "summary": "Landlord withholding security deposit of Rs. 50,000 after vacating.",
    "rightsIdentified": ["Security Deposit Refund Right", "Protection Against Arbitrary Eviction"],
    "routeChosen": "Rent Authority / Rent Controller",
    "evidence": ["Lease agreement", "Move-out inspection photos", "Bank transfer of deposit"],
}


# ──────────────────────────────────────────────────────────────────────────────
# Helper: clean database before/after tests
# ──────────────────────────────────────────────────────────────────────────────

def _clean_db() -> None:
    """Delete all test cases."""
    db = SessionLocal()
    try:
        db.query(Case).delete()
        db.commit()
    finally:
        db.close()


# ──────────────────────────────────────────────────────────────────────────────
# TESTS: Calculation logic (unit)
# ──────────────────────────────────────────────────────────────────────────────

def test_evidence_strength_full_pipeline():
    """Full pipeline case with no missing data, 3 green rights, procedure steps."""
    score = calculate_evidence_strength(
        INSTAGRAM_PROCEED_OUTPUT["confirmedCase"],
        INSTAGRAM_PROCEED_OUTPUT["rightsAnalysis"],
        INSTAGRAM_PROCEED_OUTPUT["justiceRoute"],
    )
    # 0 missing = 40 base, 3 green = 22.5, procedure = 20, total = 82.5
    assert 82 <= score <= 83


def test_evidence_strength_with_missing_data():
    """Case with missing data should have lower score."""
    case_with_missing = INSTAGRAM_PROCEED_OUTPUT["confirmedCase"].copy()
    case_with_missing["missingData"] = ["Respondent identity", "Transaction amount"]
    
    score = calculate_evidence_strength(
        case_with_missing,
        INSTAGRAM_PROCEED_OUTPUT["rightsAnalysis"],
        INSTAGRAM_PROCEED_OUTPUT["justiceRoute"],
    )
    # 2 missing = 20 base, 3 green = 22.5, procedure = 20, total = 62.5
    assert 62 <= score <= 63


def test_evidence_strength_manual_compile():
    """Manual compile with user evidence."""
    confirmed = {
        "disputeType": "test",
        "missingData": ["A", "B", "C"],
        "confirmed": False,
    }
    rights = {"rights": [{"category": "yellow"}, {"category": "yellow"}]}
    justice = {"procedureSteps": []}
    user_evidence = ["Doc 1", "Doc 2", "Doc 3"]
    
    score = calculate_evidence_strength(confirmed, rights, justice, user_evidence)
    # 3 missing = 10 base, 0 green = 0, no procedure = 0, 3 user = 7.5, total = 17.5
    assert 17 <= score <= 18


def test_resolution_readiness_active():
    """Active case with partial progress."""
    readiness = calculate_resolution_readiness(
        evidence_strength=80,
        justice_route={"procedureSteps": [{}, {}, {}]},
        status=CaseStatus.ACTIVE,
        procedure_steps_completed=1,
    )
    # 80*0.4 + (1/3)*100*0.4 + 20*0.2 = 32 + 13.33 + 4 = 49.33
    assert 49 <= readiness <= 50


def test_resolution_readiness_awaiting():
    """Awaiting response status."""
    readiness = calculate_resolution_readiness(
        evidence_strength=60,
        justice_route={"procedureSteps": [{}, {}, {}]},
        status=CaseStatus.AWAITING_RESPONSE,
        procedure_steps_completed=2,
    )
    # 60*0.4 + (2/3)*100*0.4 + 50*0.2 = 24 + 26.67 + 10 = 60.67
    assert 60 <= readiness <= 61


def test_resolution_readiness_resolved():
    """Resolved case should be 100."""
    readiness = calculate_resolution_readiness(
        evidence_strength=0,
        justice_route={},
        status=CaseStatus.RESOLVED,
        procedure_steps_completed=0,
    )
    assert readiness == 100


def test_current_action_active():
    """Active case should show next step."""
    justice = {
        "procedureSteps": [
            {"stepNumber": 1, "action": "Step one", "expectedDuration": "1 hour"},
            {"stepNumber": 2, "action": "Step two", "expectedDuration": "2 hours"},
        ]
    }
    action = determine_current_action(justice, 0, CaseStatus.ACTIVE)
    assert "Step 1" in action
    assert "Step one" in action


def test_current_action_completed():
    """All steps completed."""
    justice = {"procedureSteps": [{"stepNumber": 1, "action": "Only step"}]}
    action = determine_current_action(justice, 1, CaseStatus.ACTIVE)
    assert "completed" in action.lower()


def test_current_action_resolved():
    """Resolved case."""
    action = determine_current_action({}, 0, CaseStatus.RESOLVED)
    assert "resolved" in action.lower()


# ──────────────────────────────────────────────────────────────────────────────
# TESTS: Service layer (integration)
# ──────────────────────────────────────────────────────────────────────────────

def test_create_case_from_proceed():
    """Create case from full pipeline output."""
    _clean_db()
    
    dashboard = create_case_from_proceed(INSTAGRAM_PROCEED_OUTPUT)
    
    assert isinstance(dashboard.id, uuid.UUID)
    assert dashboard.disputeType == "online purchase fraud"
    assert dashboard.evidenceStrength > 80
    assert dashboard.resolutionReadiness > 35  # 82.5*0.4 + 0*0.4 + 20*0.2 = 37
    assert "Step 1" in dashboard.currentActionNeeded
    assert dashboard.status == CaseStatus.ACTIVE
    assert len(dashboard.statusHistory) == 1
    assert dashboard.procedureStepsTotal == 3
    assert dashboard.procedureStepsCompleted == 0
    
    # Verify in DB
    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.id == str(dashboard.id)).first()
        assert case is not None
        assert case.evidence_strength == dashboard.evidenceStrength
    finally:
        db.close()


def test_create_case_from_compile():
    """Create case from manual compilation."""
    _clean_db()
    
    dashboard = create_case_from_compile(COMPILE_INPUT)
    
    assert isinstance(dashboard.id, uuid.UUID)
    assert dashboard.disputeType == "landlord-tenant dispute"
    assert dashboard.evidenceStrength > 10  # Has user evidence
    assert dashboard.resolutionReadiness > 0
    assert "manually compiled" in dashboard.currentActionNeeded.lower()
    assert dashboard.status == CaseStatus.ACTIVE
    assert dashboard.rightsSummary["yellow"] == 2
    assert dashboard.recommendedRoute == "Rent Authority / Rent Controller"
    
    # Verify in DB
    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.id == str(dashboard.id)).first()
        assert case is not None
        assert case.confirmed_case["source"] == "manual_compile"
    finally:
        db.close()


def test_get_case_dashboard():
    """Fetch dashboard for existing case."""
    _clean_db()
    
    created = create_case_from_proceed(INSTAGRAM_PROCEED_OUTPUT)
    fetched = get_case_dashboard(str(created.id))
    
    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.disputeType == created.disputeType
    assert fetched.evidenceStrength == created.evidenceStrength


def test_get_case_dashboard_not_found():
    """Fetch non-existent case returns None."""
    result = get_case_dashboard(str(uuid.uuid4()))
    assert result is None


def test_update_case_adds_note():
    """Update case with progress note."""
    _clean_db()
    
    created = create_case_from_proceed(INSTAGRAM_PROCEED_OUTPUT)
    original_updated = created.updatedAt
    
    updated = update_case(str(created.id), {
        "note": "Filed complaint on cybercrime.gov.in, got reference #CYB12345",
        "newStatus": "awaiting_response",
        "evidenceAdded": ["Cybercrime complaint reference #CYB12345"],
    })
    
    assert updated is not None
    assert updated.id == created.id
    assert len(updated.statusHistory) == 2
    assert updated.status == "awaiting_response"
    assert "CYB12345" in updated.statusHistory[-1].note
    assert updated.evidenceStrength > created.evidenceStrength  # New evidence added
    assert updated.resolutionReadiness > created.resolutionReadiness
    assert updated.updatedAt >= original_updated


def test_update_case_completes_step():
    """Update with 'completed' keyword advances progress."""
    _clean_db()
    
    created = create_case_from_proceed(INSTAGRAM_PROCEED_OUTPUT)
    
    # First update - completed step 1
    updated1 = update_case(str(created.id), {
        "note": "Completed step 1: Filed complaint on cybercrime.gov.in",
        "evidenceAdded": ["Complaint filed"],
    })
    assert updated1.procedureStepsCompleted == 1
    assert "Step 2" in updated1.currentActionNeeded
    
    # Second update - completed step 2
    updated2 = update_case(str(created.id), {
        "note": "Completed step 2: Submitted UPI transaction details",
        "evidenceAdded": ["UPI transaction screenshot"],
    })
    assert updated2.procedureStepsCompleted == 2
    assert "Step 3" in updated2.currentActionNeeded


def test_update_case_not_found():
    """Update non-existent case returns None."""
    result = update_case(str(uuid.uuid4()), {"note": "Test"})
    assert result is None


# ──────────────────────────────────────────────────────────────────────────────
# TESTS: HTTP endpoints
# ──────────────────────────────────────────────────────────────────────────────

def test_execute_endpoint():
    """POST /api/case/execute creates case from proceed output."""
    _clean_db()
    
    response = client.post("/api/case/execute", json=INSTAGRAM_PROCEED_OUTPUT)
    
    assert response.status_code == 200, response.text
    body = response.json()
    
    assert "caseId" in body
    assert "dashboard" in body
    assert body["dashboard"]["disputeType"] == "online purchase fraud"
    assert body["dashboard"]["evidenceStrength"] > 80
    assert body["dashboard"]["procedureStepsTotal"] == 3


def test_dashboard_endpoint():
    """GET /api/case/{case_id}/dashboard returns case state."""
    _clean_db()
    
    # Create via execute
    exec_resp = client.post("/api/case/execute", json=INSTAGRAM_PROCEED_OUTPUT)
    case_id = exec_resp.json()["caseId"]
    
    # Fetch dashboard
    response = client.get(f"/api/case/{case_id}/dashboard")
    
    assert response.status_code == 200, response.text
    body = response.json()
    
    assert body["id"] == case_id
    assert body["disputeType"] == "online purchase fraud"
    assert body["rightsSummary"]["green"] == 3
    assert body["rightsSummary"]["yellow"] == 1
    assert body["recommendedRoute"] == "National Cybercrime Reporting Portal (cybercrime.gov.in)"


def test_dashboard_endpoint_not_found():
    """GET non-existent case returns 404."""
    response = client.get(f"/api/case/{uuid.uuid4()}/dashboard")
    assert response.status_code == 404


def test_update_endpoint():
    """POST /api/case/{case_id}/update records progress."""
    _clean_db()
    
    exec_resp = client.post("/api/case/execute", json=INSTAGRAM_PROCEED_OUTPUT)
    case_id = exec_resp.json()["caseId"]
    
    response = client.post(f"/api/case/{case_id}/update", json={
        "note": "Called 1930 helpline, got docket number DL2024001",
        "newStatus": "awaiting_response",
        "evidenceAdded": ["Helpline docket DL2024001"],
    })
    
    assert response.status_code == 200, response.text
    body = response.json()
    
    assert body["caseId"] == case_id
    assert body["dashboard"]["status"] == "awaiting_response"
    assert len(body["dashboard"]["statusHistory"]) == 2
    assert "DL2024001" in body["dashboard"]["statusHistory"][-1]["note"]
    assert body["dashboard"]["evidenceStrength"] > exec_resp.json()["dashboard"]["evidenceStrength"]


def test_update_endpoint_not_found():
    """Update non-existent case returns 404."""
    response = client.post(f"/api/case/{uuid.uuid4()}/update", json={"note": "Test"})
    assert response.status_code == 404


def test_compile_endpoint():
    """POST /api/case/compile creates case from manual input."""
    _clean_db()
    
    response = client.post("/api/case/compile", json=COMPILE_INPUT)
    
    assert response.status_code == 200, response.text
    body = response.json()
    
    assert "caseId" in body
    assert body["dashboard"]["disputeType"] == "landlord-tenant dispute"
    assert body["dashboard"]["rightsSummary"]["yellow"] == 2
    assert body["dashboard"]["recommendedRoute"] == "Rent Authority / Rent Controller"
    assert "manually compiled" in body["dashboard"]["currentActionNeeded"].lower()


# ──────────────────────────────────────────────────────────────────────────────
# TEST: Full flow - execute -> dashboard -> update -> dashboard
# ──────────────────────────────────────────────────────────────────────────────

def test_full_execution_flow():
    """End-to-end: execute, check dashboard, update, check dashboard again."""
    _clean_db()
    
    # 1. Execute
    exec_resp = client.post("/api/case/execute", json=INSTAGRAM_PROCEED_OUTPUT)
    assert exec_resp.status_code == 200
    case_id = exec_resp.json()["caseId"]
    initial_dash = exec_resp.json()["dashboard"]
    assert initial_dash["procedureStepsCompleted"] == 0
    assert initial_dash["status"] == "active"
    
    # 2. Dashboard fetch
    dash_resp = client.get(f"/api/case/{case_id}/dashboard")
    assert dash_resp.status_code == 200
    assert dash_resp.json()["id"] == case_id
    
    # 3. Update - complete step 1
    upd1 = client.post(f"/api/case/{case_id}/update", json={
        "note": "Completed step 1: Filed cybercrime complaint, got ref #CYB123",
        "evidenceAdded": ["Cybercrime complaint reference #CYB123"],
    })
    assert upd1.status_code == 200
    assert upd1.json()["dashboard"]["procedureStepsCompleted"] == 1
    assert "Step 2" in upd1.json()["dashboard"]["currentActionNeeded"]
    
    # 4. Update - complete step 2
    upd2 = client.post(f"/api/case/{case_id}/update", json={
        "note": "Completed step 2: Submitted UPI transaction details and seller info",
        "evidenceAdded": ["UPI transaction ID", "Seller Instagram handle"],
    })
    assert upd2.status_code == 200
    assert upd2.json()["dashboard"]["procedureStepsCompleted"] == 2
    assert "Step 3" in upd2.json()["dashboard"]["currentActionNeeded"]
    
    # 5. Update - complete step 3
    upd3 = client.post(f"/api/case/{case_id}/update", json={
        "note": "Completed step 3: Got complaint acknowledgment. Now awaiting investigation.",
        "newStatus": "awaiting_response",
        "evidenceAdded": ["Complaint acknowledgment receipt"],
    })
    assert upd3.status_code == 200
    dash3 = upd3.json()["dashboard"]
    assert dash3["procedureStepsCompleted"] == 3
    assert dash3["status"] == "awaiting_response"
    assert "completed" in dash3["currentActionNeeded"].lower()
    
    # 6. Final dashboard
    final = client.get(f"/api/case/{case_id}/dashboard")
    assert final.status_code == 200
    final_dash = final.json()
    assert final_dash["procedureStepsCompleted"] == 3
    assert final_dash["status"] == "awaiting_response"
    assert len(final_dash["statusHistory"]) == 4  # Initial + 3 updates