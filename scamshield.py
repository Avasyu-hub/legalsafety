import json
from fastapi import APIRouter
from pydantic import BaseModel
from backend_utils.llm import ask_gemini_text

router = APIRouter()

class MessageInput(BaseModel):
    message: str

PROMPT_TEMPLATE = """
You are a scam-detection assistant. Analyze this message (SMS/WhatsApp/email) for scam or legal red flags:

MESSAGE: "{message}"

CRITICAL INSTRUCTION - DOMAIN TYPOSQUATTING / LOOKALIKE DETECTION:
Explicitly scan ANY URLs or domain names mentioned in the message for character substitution tricks and typosquatting. This is a HIGH-RISK signal ON ITS OWN.
Look for and flag:
- Number-for-letter substitutions: 0→o, 1→l/i, 3→e, 4→a, 5→s, 7→t, 8→b, 9→g
- Character combinations: rn→m, vv→w, cl→d, nn→m
- Extra/missing hyphens or subdomains (e.g., "amazon-security.com", "amaz0n.redelivery.com")
- Domains that closely resemble but don't EXACTLY match well-known brands (Amazon, Flipkart, banks, delivery services, payment portals, government sites, etc.)
- Subdomain abuse (e.g., "amazon.phishersite.com", "security-amazon.fake.com")
Any detected lookalike/typosquatted domain = automatic HIGH RISK.

Return ONLY valid JSON in this exact format, nothing else:
{{
  "red_flags": ["...", "..."],
  "risk_level": "Low/Medium/High",
  "safe_action": "ignore/verify/report",
  "explanation": "..."
}}
"""

@router.post("/check")
async def check_message(input: MessageInput):
    prompt = PROMPT_TEMPLATE.format(message=input.message)
    result_text = ask_gemini_text(prompt)
    try:
        cleaned = result_text.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(cleaned)
    except Exception:
        return {"raw_response": result_text}