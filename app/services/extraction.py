"""Rule-based Legal DNA extraction reusable by other Nyaya360 modules.

This is deliberately deterministic and transparent. It provides an immediately useful
baseline; an LLM/NLP implementation can later replace its internals without changing
the API or callers.
"""
import re
from datetime import datetime

from app.models.legal_dna import KeyEvent, LegalDNAResponse, Language

UNKNOWN = "Unknown"

DISPUTE_PATTERNS = [
    ("domestic violence", r"\b(domestic violence|dowry|dahej|maar(?:ta|ti)? hai|पीटता|दहेज|পারিবারিক নির্যাতন)\b"),
    ("consumer complaint", r"\b(consumer|defective|refund|warranty|product|service provider|ग्राहक|खराब सामान|ভোক্তা)\b"),
    ("property dispute", r"\b(property|land|plot|flat|house|tenant|landlord|जमीन|मकान|किरायेदार|জমি|বাড়ি)\b"),
    ("employment dispute", r"\b(salary|employer|job|termination|fired|office|वेतन|नौकरी|চাকরি|বেতন)\b"),
    ("contract dispute", r"\b(contract|agreement|breach|payment due|करार|চুক্তি)\b"),
    ("criminal complaint", r"\b(fraud|cheat(?:ed|ing)?|theft|stolen|threat|police|धोखा|चोरी|धमकी|প্রতারণা|চুরি)\b"),
]


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip(" ,.;:-")


def _first_match(patterns: list[str], text: str) -> str:
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.UNICODE)
        if match:
            return _clean(match.group(1))
    return UNKNOWN


def _extract_amount(text: str) -> float | None:
    patterns = [
        r"(?:₹|rs\.?|inr|rupees?|taka|tk\.?|টাকা)\s*([\d,]+(?:\.\d{1,2})?)",
        r"([\d,]+(?:\.\d{1,2})?)\s*(?:rupees?|rs\.?|taka|টাকা)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1).replace(",", ""))
            except ValueError:
                pass
    return None


def _extract_events(text: str) -> list[KeyEvent]:
    date_pattern = r"\b(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+\d{4})?)\b"
    events: list[KeyEvent] = []
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        match = re.search(date_pattern, sentence, re.IGNORECASE)
        if match:
            events.append(KeyEvent(date=match.group(0), description=_clean(sentence)))
    return events[:10]


def _detect_language(story: str, requested: Language) -> str:
    if requested != "hinglish":
        return requested
    # Devanagari plus Latin legal vocabulary is a useful Hinglish signal. The API
    # honors the user's explicit selection because script-only detection is lossy.
    return "hinglish"


def extract_legal_dna(story: str, language: Language, transcribed_text: str | None = None) -> LegalDNAResponse:
    """Extract a structured case summary from unstructured English/Indic text."""
    normalized = _clean(story)
    lower = normalized.lower()
    dispute_type = next((label for label, pattern in DISPUTE_PATTERNS if re.search(pattern, lower, re.UNICODE)), UNKNOWN)
    claimant = _first_match([
        r"(?:main|mai|mein)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}?)(?=\s+(?:hoon|hun|hu|h(?:u|oo)n)\b|[,.।]|$)",
        r"(?:i am|i'm|main|mai|mein|mera naam hai|my name is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})",
        r"(?:मैं|আমার নাম)\s+([\w .'-]{2,60})",
    ], normalized)
    respondent = _first_match([
        r"(?:against|versus|vs\.?)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})",
        r"(?:my|mera|mere)\s+(?:landlord|employer|husband|wife|seller|builder|company)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})",
        r"(?:के खिलाफ|বিরুদ্ধে)\s+([\w .'-]{2,60})",
    ], normalized)
    amount = _extract_amount(normalized)
    events = _extract_events(normalized)

    status_match = re.search(r"(?:currently|now|abhi|ab|currently status)\s*[:, -]?\s*([^.!?।]{5,180})", normalized, re.IGNORECASE)
    current_status = _clean(status_match.group(1)) if status_match else "Case status is not clearly stated."

    missing: list[str] = []
    if dispute_type == UNKNOWN:
        missing.append("Nature of the legal dispute")
    if claimant == UNKNOWN:
        missing.append("Claimant's name")
    if respondent == UNKNOWN:
        missing.append("Respondent's identity")
    if amount is None:
        missing.append("Monetary amount or relief sought")
    if not events:
        missing.append("Dates of key events")
    if current_status == "Case status is not clearly stated.":
        missing.append("Current case status or action already taken")

    return LegalDNAResponse(
        disputeType=dispute_type,
        claimant=claimant,
        respondent=respondent,
        amount=amount,
        keyEvents=events,
        currentStatus=current_status,
        missingData=missing,
        detectedLanguage=_detect_language(normalized, language),
        transcribedText=transcribed_text,
    )
