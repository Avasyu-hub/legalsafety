"""Live OpenRouter integration tests.

These tests make real requests to the free Nemotron model and require a valid
OPENROUTER_API_KEY in .env. They may be rate-limited by OpenRouter's free daily cap.
"""
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_text_extraction_returns_valid_llm_legal_dna() -> None:
    response = client.post(
        "/api/legal-dna/text",
        json={
            "userStory": "I am Anita Sharma. On 12/05/2025 I bought a defective phone for Rs. 15000. The seller refused my refund.",
            "language": "en",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["claimant"] == "Anita Sharma"
    assert body["amount"] == 15000.0
    assert body["claimantConfidence"] in {"high", "medium", "low"}
    assert all(event["confidence"] in {"high", "medium", "low"} for event in body["keyEvents"])


def test_confirm_endpoint_merges_answers_with_llm() -> None:
    response = client.post(
        "/api/legal-dna/confirm",
        json={
            "disputeType": "consumer complaint", "disputeTypeConfidence": "high",
            "claimant": "Anita Sharma", "claimantConfidence": "high",
            "respondent": "Unknown", "respondentConfidence": "low",
            "amount": None, "amountConfidence": "low", "keyEvents": [],
            "currentStatus": "No action recorded.", "currentStatusConfidence": "low",
            "missingData": ["Respondent's identity", "Monetary amount or relief sought", "Dates of key events"],
            "detectedLanguage": "en", "transcribedText": None,
            "answers": {
                "Respondent's identity": "The seller's Instagram handle is @xyzshop.",
                "Monetary amount or relief sought": "I want a refund of Rs. 15,000.",
                "Dates of key events": "Around 10th August the seller refused the refund and blocked my account the next day.",
            },
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["confirmed"] is True
    assert "@xyzshop" in body["respondent"]
    assert body["amount"] == 15000.0
    assert len(body["keyEvents"]) >= 2
    assert "Respondent's identity" not in body["missingData"]
