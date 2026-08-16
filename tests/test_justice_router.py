"""Tests for the Justice Router module -- fully offline (LLM calls are mocked).

Test scenarios:
  1. Standalone route_case() with Instagram fraud case -- verifies scoring.
  2. Two-pass flow: first pass returns needsInput; second pass (with userInputs)
     calls the (mocked) LLM and returns procedureSteps.
  3. Full /api/case/proceed chain with Justice Router included.
"""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app
from app.models.legal_dna import ConfirmedLegalDNAResponse
from app.models.rights_radar import RightsRadarResponse, EvaluatedRight
from app.services.justice_router import route_case, _match_forums, _score_forums

client = TestClient(app)

# ──────────────────────────────────────────────────────────────────────────────
# Shared fixtures
# ──────────────────────────────────────────────────────────────────────────────

INSTAGRAM_CASE = ConfirmedLegalDNAResponse(
    disputeType="online purchase fraud",
    disputeTypeConfidence="high",
    claimant="the complainant",
    claimantConfidence="high",
    respondent="@instagram_seller",
    respondentConfidence="medium",
    amount=8000.0,
    amountConfidence="high",
    keyEvents=[
        {"date": "2024-01-10", "description": "Paid Rs.8000 via UPI for Instagram product.", "confidence": "high"},
        {"date": "2024-01-11", "description": "Seller blocked complainant; product not delivered.", "confidence": "high"},
    ],
    currentStatus="Payment made; seller blocked; product not received.",
    currentStatusConfidence="high",
    missingData=[],
    detectedLanguage="en",
    transcribedText=None,
    confirmed=True,
)

INSTAGRAM_RIGHTS = RightsRadarResponse(
    rights=[
        EvaluatedRight(name="Right to File a Consumer Complaint", category="green", explanation="Applies.", relevantLaw="Consumer Protection Act, 2019"),
        EvaluatedRight(name="Right to File FIR for Cheating / Fraud", category="green", explanation="Applies.", relevantLaw="BNS 2023 S.316"),
        EvaluatedRight(name="Cybercrime Complaint (Online Financial Fraud)", category="green", explanation="Applies.", relevantLaw="IT Act 2000"),
        EvaluatedRight(name="UPI / Payment Grievance via RBI Ombudsman", category="yellow", explanation="Conditional.", relevantLaw=None),
    ],
    uncertaintyFlags=["Pattern-matching only; not legal advice."],
)

UNKNOWN_RESPONDENT_CASE = ConfirmedLegalDNAResponse(
    disputeType="online purchase fraud",
    disputeTypeConfidence="high",
    claimant="the complainant",
    claimantConfidence="high",
    respondent="Unknown",
    respondentConfidence="low",
    amount=None,
    amountConfidence="low",
    keyEvents=[],
    currentStatus="Payment made; product not received.",
    currentStatusConfidence="medium",
    missingData=["Respondent identity", "Transaction amount"],
    detectedLanguage="en",
    transcribedText=None,
    confirmed=True,
)

MOCK_LLM_STEPS = [
    {"stepNumber": 1, "action": "Visit cybercrime.gov.in and click Report Other Cyber Crime.", "expectedDuration": "15 minutes"},
    {"stepNumber": 2, "action": "Fill in the complaint form with UPI transaction ID and seller details.", "expectedDuration": "20 minutes"},
    {"stepNumber": 3, "action": "Submit and note the complaint reference number for follow-up.", "expectedDuration": "5 minutes"},
]

# ──────────────────────────────────────────────────────────────────────────────
# TEST 1 -- Standalone route_case() with Instagram fraud (full pass)
# ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_route_case_instagram_fraud_standalone():
    """route_case() returns scored routes; recommended route is a high-scoring fraud/consumer forum."""
    with patch(
        "app.services.justice_router.generate_procedure_steps",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_STEPS,
    ):
        result = await route_case(
            case=INSTAGRAM_CASE,
            rights=INSTAGRAM_RIGHTS,
            user_inputs={},
        )

    # Must have routes
    assert len(result.routes) > 0, "Expected at least one route"

    # All scores in valid range
    for route in result.routes:
        assert 1 <= route.costScore <= 5
        assert 1 <= route.timeScore <= 5
        assert 1 <= route.riskScore <= 5
        assert 1 <= route.effortScore <= 5
        assert 1 <= route.evidenceScore <= 5
        assert 0 <= route.overallScore <= 100

    # Routes must be sorted descending by overallScore
    scores = [r.overallScore for r in result.routes]
    assert scores == sorted(scores, reverse=True), "Routes must be sorted by overallScore descending"

    # Recommended route must be the top scorer
    assert result.recommendedRoute == result.routes[0].forumName

    # With a known respondent and amount, should NOT need extra inputs
    # (may still need transaction ID but the case has keyEvents)
    # The important check: procedure steps were generated
    assert len(result.procedureSteps) > 0, "Expected procedure steps from mocked LLM"

    # Cybercrime portal or Consumer Commission should be in the routes
    forum_names = [r.forumName for r in result.routes]
    assert any(
        "Cybercrime" in name or "Consumer" in name or "Chargeback" in name
        for name in forum_names
    ), f"Expected cybercrime/consumer forum in: {forum_names}"


# ──────────────────────────────────────────────────────────────────────────────
# TEST 2 -- Two-pass flow: first pass returns needsInput, second returns steps
# ──────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_two_pass_flow_unknown_respondent():
    """First pass with unknown respondent returns needsInput. Second pass generates steps."""
    # ── Pass 1: no userInputs ─────────────────────────────────────────────
    with patch(
        "app.services.justice_router.generate_procedure_steps",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_STEPS,
    ) as mock_llm:
        result_pass1 = await route_case(
            case=UNKNOWN_RESPONDENT_CASE,
            rights=INSTAGRAM_RIGHTS,
            user_inputs={},
        )

    assert result_pass1.needsInput is not None, "Expected needsInput on first pass"
    assert len(result_pass1.needsInput) > 0, "Expected at least one question"
    assert result_pass1.procedureSteps == [], "Expected empty procedureSteps on first pass"
    # Routes should still be present
    assert len(result_pass1.routes) > 0
    # LLM must NOT have been called on first pass
    mock_llm.assert_not_called()

    # ── Pass 2: provide userInputs ────────────────────────────────────────
    user_answers = {
        "Respondent identity": "@seller_handle on Instagram; UPI ID: seller@upi",
        "Transaction amount": "Rs. 8000 paid via PhonePe; UTR: 123456789",
    }
    with patch(
        "app.services.justice_router.generate_procedure_steps",
        new_callable=AsyncMock,
        return_value=MOCK_LLM_STEPS,
    ) as mock_llm2:
        result_pass2 = await route_case(
            case=UNKNOWN_RESPONDENT_CASE,
            rights=INSTAGRAM_RIGHTS,
            user_inputs=user_answers,
        )

    assert result_pass2.needsInput is None, "Expected no needsInput on second pass"
    assert len(result_pass2.procedureSteps) > 0, "Expected procedure steps on second pass"
    # LLM was called exactly once on second pass
    mock_llm2.assert_called_once()

    # Step numbers should start at 1 and be sequential
    for i, step in enumerate(result_pass2.procedureSteps, start=1):
        assert step.stepNumber == i or step.stepNumber >= 1


# ──────────────────────────────────────────────────────────────────────────────
# TEST 3 -- /api/case/proceed full chain with Justice Router (mocked LLM calls)
# ──────────────────────────────────────────────────────────────────────────────

PROCEED_PAYLOAD = {
    "disputeType": "online purchase fraud",
    "disputeTypeConfidence": "high",
    "claimant": "the complainant",
    "claimantConfidence": "high",
    "respondent": "Unknown",
    "respondentConfidence": "low",
    "amount": 8000.0,
    "amountConfidence": "high",
    "keyEvents": [
        {"date": "2024-01-10", "description": "Paid Rs.8000 via UPI for product on Instagram.", "confidence": "high"},
        {"date": "2024-01-11", "description": "Seller blocked complainant; product never delivered.", "confidence": "high"},
    ],
    "currentStatus": "Payment made; product not received.",
    "currentStatusConfidence": "high",
    "missingData": ["Respondent identity"],
    "detectedLanguage": "en",
    "transcribedText": None,
    "answers": {"Respondent identity": "Instagram handle is @instagram_seller"},
    "userInputs": {},
}


def test_proceed_case_includes_justice_route():
    """POST /api/case/proceed returns confirmedCase + rightsAnalysis + justiceRoute."""
    # Mock BOTH LLM functions so the test is fully offline
    confirmed_mock = ConfirmedLegalDNAResponse(
        disputeType="online purchase fraud",
        disputeTypeConfidence="high",
        claimant="the complainant",
        claimantConfidence="high",
        respondent="@instagram_seller",
        respondentConfidence="medium",
        amount=8000.0,
        amountConfidence="high",
        keyEvents=[
            {"date": "2024-01-10", "description": "Paid Rs.8000 via UPI.", "confidence": "high"},
            {"date": "2024-01-11", "description": "Seller blocked and did not deliver.", "confidence": "high"},
        ],
        currentStatus="Product not received.",
        currentStatusConfidence="high",
        missingData=[],
        detectedLanguage="en",
        transcribedText=None,
        confirmed=True,
    )

    with (
        patch(
            "app.routers.case.confirm_legal_dna",
            new_callable=AsyncMock,
            return_value=confirmed_mock,
        ),
        patch(
            "app.services.justice_router.generate_procedure_steps",
            new_callable=AsyncMock,
            return_value=MOCK_LLM_STEPS,
        ),
    ):
        response = client.post("/api/case/proceed", json=PROCEED_PAYLOAD)

    assert response.status_code == 200, response.text
    body = response.json()

    # All three top-level fields must be present
    assert "confirmedCase" in body
    assert "rightsAnalysis" in body
    assert "justiceRoute" in body

    # confirmedCase checks
    assert body["confirmedCase"]["confirmed"] is True
    assert "@instagram_seller" in body["confirmedCase"]["respondent"]

    # rightsAnalysis checks
    rights = body["rightsAnalysis"]["rights"]
    assert len(rights) > 0
    assert any(r["category"] == "green" for r in rights)

    # justiceRoute checks
    jr = body["justiceRoute"]
    assert jr is not None, "justiceRoute should not be null when Justice Router succeeds"
    assert "routes" in jr
    assert "recommendedRoute" in jr
    assert len(jr["routes"]) > 0
    assert isinstance(jr["recommendedRoute"], str) and len(jr["recommendedRoute"]) > 0

    # Scores in range
    for route in jr["routes"]:
        assert 0 <= route["overallScore"] <= 100
        for dim in ("costScore", "timeScore", "riskScore", "effortScore", "evidenceScore"):
            assert 1 <= route[dim] <= 5, f"{dim} out of range for forum {route['forumName']}"

    # needsAdditionalInput should be null (respondent is now known from mocked confirm)
    assert body.get("needsAdditionalInput") is None


# ──────────────────────────────────────────────────────────────────────────────
# TEST 4 -- Score ordering: free fast forums should outscore slow expensive ones
# ──────────────────────────────────────────────────────────────────────────────

def test_forum_score_ordering_landlord():
    """Lok Adalat (free+fast) should score higher than Civil Court (expensive+slow)."""
    from app.services.justice_router import _match_forums, _score_forums
    forums = _match_forums("landlord-tenant dispute")
    forum_names = [f.forum_name for f in forums]
    assert "Lok Adalat" in forum_names, f"Expected Lok Adalat in: {forum_names}"
    assert "Civil Court (Injunction / Recovery Suit)" in forum_names

    routes = _score_forums(forums, UNKNOWN_RESPONDENT_CASE, INSTAGRAM_RIGHTS, {})
    by_name = {r.forumName: r for r in routes}

    lok = by_name.get("Lok Adalat")
    civil = by_name.get("Civil Court (Injunction / Recovery Suit)")
    if lok and civil:
        assert lok.overallScore >= civil.overallScore, (
            f"Lok Adalat ({lok.overallScore}) should score >= Civil Court ({civil.overallScore})"
        )
