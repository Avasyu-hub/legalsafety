"""LLM-based confirmation and merging of a Legal DNA record."""
import json

from app.models.legal_dna import ConfirmedLegalDNAResponse, LegalDNAConfirmRequest
from app.services.openrouter import generate_legal_dna


CONFIRMATION_SYSTEM_PROMPT = """You are confirming a structured legal case. Return ONLY one valid JSON object matching the LegalDNAResponse schema below:
{
  "disputeType": "string", "disputeTypeConfidence": "high|medium|low",
  "claimant": "string", "claimantConfidence": "high|medium|low",
  "respondent": "string", "respondentConfidence": "high|medium|low",
  "amount": "number or null", "amountConfidence": "high|medium|low",
  "keyEvents": [{"date": "string", "description": "string", "confidence": "high|medium|low"}],
  "currentStatus": "string", "currentStatusConfidence": "high|medium|low",
  "missingData": ["string"], "detectedLanguage": "string", "transcribedText": "string or null"
}
The user supplies an existing case and answers keyed by its missingData questions. Intelligently merge supported answers into the relevant fields. Extract concise identifiers (for example @handle, company, person, email) instead of retaining explanatory sentences. Split separate actions into separate keyEvents and normalize dates where possible. Remove a missingData item only when the answer resolves it; retain unanswered or still-unclear items. Preserve reliable existing information unless an answer corrects it. Never invent facts. Use "the complainant" only for an unnamed claimant and "Unknown" only for an unnamed respondent. detectedLanguage and transcribedText must match the supplied case exactly."""


async def confirm_legal_dna(payload: LegalDNAConfirmRequest) -> ConfirmedLegalDNAResponse:
    """Ask the LLM to merge answers, then mark the validated result as confirmed."""
    existing_case = payload.model_dump(exclude={"answers"})
    result = await generate_legal_dna(
        CONFIRMATION_SYSTEM_PROMPT,
        json.dumps({"case": existing_case, "answers": payload.answers}, ensure_ascii=False),
    )
    result = result.model_copy(update={
        "detectedLanguage": payload.detectedLanguage,
        "transcribedText": payload.transcribedText,
    })
    return ConfirmedLegalDNAResponse.model_validate({**result.model_dump(), "confirmed": True})
