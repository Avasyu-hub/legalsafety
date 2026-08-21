"""LLM-based Legal DNA extraction."""
import json

from app.models.legal_dna import LegalDNAResponse, Language
from app.services.openrouter import generate_legal_dna


EXTRACTION_SYSTEM_PROMPT = """You extract legal-case facts from a user's account. Return ONLY one valid JSON object matching this exact schema:
{
  "disputeType": "string", "disputeTypeConfidence": "high|medium|low",
  "claimant": "string", "claimantConfidence": "high|medium|low",
  "respondent": "string", "respondentConfidence": "high|medium|low",
  "amount": "number or null", "amountConfidence": "high|medium|low",
  "keyEvents": [{"date": "string", "description": "string", "confidence": "high|medium|low"}],
  "currentStatus": "string", "currentStatusConfidence": "high|medium|low",
  "missingData": ["string"], "detectedLanguage": "string", "transcribedText": "string or null"
}
Extract only information supported by the story. If the claimant is unnamed, use exactly "the complainant"; never use an arbitrary text fragment as a name. If the respondent is unnamed, use exactly "Unknown". Set amount to null when no monetary amount or relief is stated. Split distinct actions into distinct keyEvents even when they occur in one sentence. Give clean, concise event descriptions and a plain-English currentStatus summary; never echo the user's wording as a question. missingData must list material missing facts useful for a legal next step. Confidence means confidence in the extracted value, not the legal merits. detectedLanguage must equal the language supplied by the user and transcribedText must be null."""


async def extract_legal_dna(story: str, language: Language, transcribed_text: str | None = None) -> LegalDNAResponse:
    """Use Nemotron through OpenRouter to produce a validated Legal DNA record."""
    print(f"[legal-dna] extract_legal_dna invoked (language={language}); requesting OpenRouter")
    try:
        result = await generate_legal_dna(
            EXTRACTION_SYSTEM_PROMPT,
            json.dumps({"language": language, "story": story}, ensure_ascii=False),
        )
    except Exception as exc:
        print(f"[legal-dna] extract_legal_dna failed: {type(exc).__name__}")
        raise
    print("[legal-dna] extract_legal_dna succeeded; validated LLM JSON")
    # These values originate from trusted request/voice-processing metadata, not the model.
    return result.model_copy(update={"detectedLanguage": language, "transcribedText": transcribed_text})
