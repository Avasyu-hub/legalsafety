"""Run with: pytest

Manual voice test (Sarvam key and a <=30-second clip required):
curl -X POST http://127.0.0.1:8000/api/legal-dna/voice -F "audio=@sample.mp3" -F "language=hinglish"
"""
from app.services.extraction import extract_legal_dna


def test_consumer_story_extracts_core_fields() -> None:
    result = extract_legal_dna(
        "I am Anita Sharma. On 12/05/2025 I bought a defective phone from Tech Store for Rs. 15000. Currently the store has refused my refund.",
        "en",
    )
    assert result.disputeType == "consumer complaint"
    assert result.claimant == "Anita Sharma"
    assert result.amount == 15000.0
    assert result.keyEvents[0].date == "12/05/2025"


def test_hinglish_story_extracts_property_and_amount() -> None:
    result = extract_legal_dna(
        "Main Ravi Kumar hoon. Mere landlord ne 10/01/2026 ko bina notice flat khali karne ko bola aur Rs 50000 deposit wapas nahi de raha. Abhi main legal notice bhejna chahta hoon.",
        "hinglish",
    )
    assert result.disputeType == "property dispute"
    assert result.claimant == "Ravi Kumar"
    assert result.amount == 50000.0
    assert result.detectedLanguage == "hinglish"


def test_missing_data_is_reported() -> None:
    result = extract_legal_dna("My neighbour is troubling me.", "en")
    assert "Nature of the legal dispute" in result.missingData
    assert "Claimant's name" in result.missingData
