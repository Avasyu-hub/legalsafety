"""Unit tests for the Rights Radar module.

These tests are fully offline -- no LLM or network calls are made.
All tests call the Rights Radar service directly (unit) and also via the
FastAPI TestClient (integration) so both the logic and the HTTP layer are
covered.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.legal_dna import ConfirmedLegalDNAResponse
from app.services.rights_radar import evaluate_rights

client = TestClient(app)


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _make_base_payload(**overrides) -> dict:
    """Return a minimal valid ConfirmedLegalDNAResponse payload dict."""
    base = {
        "disputeType": "consumer complaint",
        "disputeTypeConfidence": "high",
        "claimant": "the complainant",
        "claimantConfidence": "high",
        "respondent": "Unknown Seller",
        "respondentConfidence": "medium",
        "amount": None,
        "amountConfidence": "low",
        "keyEvents": [],
        "currentStatus": "Awaiting resolution.",
        "currentStatusConfidence": "medium",
        "missingData": [],
        "detectedLanguage": "en",
        "transcribedText": None,
        "confirmed": True,
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# TEST 1 -- Instagram UPI Purchase Fraud (₹8,000, seller blocked user)
#
# This is the real-world example from the specification:
#   A user paid ₹8,000 via UPI for a product advertised on Instagram.
#   The seller accepted payment, blocked the user, and never delivered.
# ---------------------------------------------------------------------------

INSTAGRAM_FRAUD_PAYLOAD = _make_base_payload(
    disputeType="online purchase fraud",
    disputeTypeConfidence="high",
    claimant="the complainant",
    claimantConfidence="high",
    respondent="@instagram_seller",
    respondentConfidence="medium",
    amount=8000.0,
    amountConfidence="high",
    keyEvents=[
        {"date": "2024-01-10", "description": "Complainant paid ₹8,000 via UPI for product advertised on Instagram.", "confidence": "high"},
        {"date": "2024-01-11", "description": "Seller blocked complainant without delivering the product.", "confidence": "high"},
    ],
    currentStatus="Payment made; seller has blocked the complainant; product not received.",
    currentStatusConfidence="high",
    missingData=["Exact Instagram handle or registered business name of seller"],
)


def test_instagram_fraud_via_http():
    """HTTP layer: verify the endpoint returns 200 with well-structured rights."""
    response = client.post("/api/rights-radar", json=INSTAGRAM_FRAUD_PAYLOAD)
    assert response.status_code == 200, response.text
    body = response.json()

    # Must have rights list and uncertaintyFlags list
    assert "rights" in body
    assert "uncertaintyFlags" in body
    assert isinstance(body["rights"], list)
    assert len(body["rights"]) > 0

    # Every right must have required fields
    for right in body["rights"]:
        assert right["category"] in {"green", "yellow", "red"}
        assert isinstance(right["name"], str) and len(right["name"]) > 0
        assert isinstance(right["explanation"], str) and len(right["explanation"]) > 0

    # Expect consumer protection rights to be present (name substring match)
    names = [r["name"] for r in body["rights"]]
    assert any("Consumer Complaint" in n or "Refund" in n for n in names), (
        f"Expected a consumer right in: {names}"
    )

    # Expect fraud / cybercrime rights due to "fraud" in disputeType
    assert any("FIR" in n or "Cybercrime" in n or "UPI" in n or "Chargeback" in n for n in names), (
        f"Expected a fraud-related right in: {names}"
    )

    # Amount is ₹8,000 -- well below ₹50 lakh -- District Commission should be green
    district_rights = [r for r in body["rights"] if "District" in r["name"]]
    if district_rights:
        assert district_rights[0]["category"] == "green", (
            "District Commission right should be green for ₹8,000 claim"
        )

    # Missing-data item should produce an uncertainty flag
    flags = body["uncertaintyFlags"]
    assert any("Missing" in f or "low confidence" in f or "Instagram" in f or "seller" in f.lower() for f in flags), (
        f"Expected at least one uncertainty flag; got: {flags}"
    )


def test_instagram_fraud_service_unit():
    """Unit-level: call evaluate_rights directly and verify output types."""
    case = ConfirmedLegalDNAResponse.model_validate(INSTAGRAM_FRAUD_PAYLOAD)
    result = evaluate_rights(case)

    assert len(result.rights) > 0
    categories = {r.category for r in result.rights}
    # A fraud case should have at least one green (actionable) right
    assert "green" in categories, f"Expected at least one green right; got categories: {categories}"

    # Disclaimer must appear in every explanation
    for right in result.rights:
        assert "not" in right.explanation.lower() and (
            "legal advice" in right.explanation.lower() or "pattern" in right.explanation.lower()
        ), f"Disclaimer missing from explanation of '{right.name}'"


# ---------------------------------------------------------------------------
# TEST 2 -- Landlord-Tenant: Security deposit withheld
# ---------------------------------------------------------------------------

LANDLORD_PAYLOAD = _make_base_payload(
    disputeType="landlord-tenant dispute",
    disputeTypeConfidence="high",
    claimant="Ritu Sharma",
    claimantConfidence="high",
    respondent="Mr. Rajesh Kumar (landlord)",
    respondentConfidence="high",
    amount=50000.0,
    amountConfidence="high",
    keyEvents=[
        {"date": "2023-11-30", "description": "Complainant vacated rented premises.", "confidence": "high"},
        {"date": "2024-01-15", "description": "Landlord refused to refund ₹50,000 security deposit.", "confidence": "high"},
    ],
    currentStatus="Security deposit withheld for 45 days after vacating.",
    currentStatusConfidence="high",
    missingData=[],
)


def test_landlord_tenant_rights():
    """Landlord-tenant dispute: verify relevant rights appear and are green."""
    response = client.post("/api/rights-radar", json=LANDLORD_PAYLOAD)
    assert response.status_code == 200, response.text
    body = response.json()

    names = [r["name"] for r in body["rights"]]
    # Expect security deposit and eviction protection rights
    assert any("Deposit" in n or "deposit" in n.lower() for n in names), (
        f"Expected a security deposit right; got: {names}"
    )
    assert any("Eviction" in n or "eviction" in n.lower() for n in names), (
        f"Expected an eviction protection right; got: {names}"
    )

    # Both parties are known (high confidence) -- no identity uncertainty flags expected
    flags = body["uncertaintyFlags"]
    identity_flags = [f for f in flags if "Respondent identity" in f or "Claimant identity" in f]
    assert len(identity_flags) == 0, (
        f"No identity uncertainty flags expected for high-confidence landlord case; got: {identity_flags}"
    )


# ---------------------------------------------------------------------------
# TEST 3 -- Unconfirmed record rejected with 422
# ---------------------------------------------------------------------------

def test_unconfirmed_record_rejected():
    """The endpoint must reject records with confirmed=False."""
    payload = _make_base_payload(confirmed=False)
    response = client.post("/api/rights-radar", json=payload)
    assert response.status_code == 422, response.text
    body = response.json()
    detail = str(body.get("detail", ""))
    assert "confirmed" in detail.lower(), f"Expected 'confirmed' in error detail; got: {detail}"


# ---------------------------------------------------------------------------
# TEST 4 -- Low-confidence fields produce uncertainty flags
# ---------------------------------------------------------------------------

def test_low_confidence_fields_generate_flags():
    """Low-confidence respondent and amount fields must surface as uncertainty flags."""
    payload = _make_base_payload(
        disputeType="consumer complaint",
        respondent="Unknown",
        respondentConfidence="low",
        amount=None,
        amountConfidence="low",
        missingData=["Respondent name", "Transaction date"],
    )
    response = client.post("/api/rights-radar", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()

    flags = body["uncertaintyFlags"]
    # Should flag respondent and amount low confidence
    assert any("Respondent" in f for f in flags), f"Expected respondent flag; got: {flags}"
    assert any("amount" in f.lower() or "Amount" in f for f in flags), (
        f"Expected amount flag; got: {flags}"
    )
    # Missing data items should also produce flags
    assert any("Missing" in f for f in flags), f"Expected missing-data flags; got: {flags}"
