"""Live end-to-end test for the automatic case workflow.

This calls OpenRouter through Legal DNA confirmation, so it requires a valid
OPENROUTER_API_KEY in .env and may be constrained by free-tier request limits.
"""
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_proceed_case_confirms_instagram_fraud_and_evaluates_rights() -> None:
    response = client.post(
        "/api/case/proceed",
        json={
            "disputeType": "online purchase fraud", "disputeTypeConfidence": "high",
            "claimant": "the complainant", "claimantConfidence": "high",
            "respondent": "Unknown", "respondentConfidence": "low",
            "amount": 8000.0, "amountConfidence": "high",
            "keyEvents": [
                {"date": "2024-01-10", "description": "The complainant paid Rs. 8,000 by UPI for a product advertised on Instagram.", "confidence": "high"},
                {"date": "2024-01-11", "description": "The seller blocked the complainant and did not deliver the product.", "confidence": "high"},
            ],
            "currentStatus": "Payment was made, but the product was not delivered.", "currentStatusConfidence": "high",
            "missingData": ["Respondent's identity"], "detectedLanguage": "en", "transcribedText": None,
            "answers": {"Respondent's identity": "The seller's Instagram handle is @instagram_seller."},
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["confirmedCase"]["confirmed"] is True
    assert "@instagram_seller" in body["confirmedCase"]["respondent"]
    assert "Respondent's identity" not in body["confirmedCase"]["missingData"]
    assert body["rightsAnalysis"]["rights"]
    consumer_right = next(right for right in body["rightsAnalysis"]["rights"] if right["name"] == "Right to File a Consumer Complaint")
    assert consumer_right["category"] == "green"
    assert isinstance(body["rightsAnalysis"]["uncertaintyFlags"], list)
