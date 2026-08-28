import asyncio
import json
from typing import Optional

import httpx
from fastapi import HTTPException, status
from pydantic import BaseModel

from config import settings


LANGUAGE_CODE_TO_NAME = {
    "en": "English",
    "hi": "Hindi",
    "bn": "Bengali",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "gu": "Gujarati",
    "mr": "Marathi",
    "pa": "Punjabi",
    "or": "Odia",
    "as": "Assamese",
}


def get_language_name(language_code: str) -> str:
    """Convert language code to full language name for LLM prompts."""
    return LANGUAGE_CODE_TO_NAME.get(language_code.lower(), "English")


def _content_from_response(body: dict) -> str:
    """Extract content from OpenRouter response with proper validation."""
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenRouter returned an unexpected response shape: {body}",
        ) from exc
    if not isinstance(content, str) or not content.strip():
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter returned an empty model response",
        )
    content = content.strip()
    if content.startswith("```") and content.endswith("```"):
        content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    return content


def _normalize_json_keys(data: dict) -> dict:
    """Normalize JSON keys case-insensitively for LLM structured responses."""
    return {k.lower(): v for k, v in data.items()}


class LLMMessage(BaseModel):
    role: str
    content: str


class LLMResponse(BaseModel):
    content: str


class OpenRouterClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: str = "https://openrouter.ai/api/v1",
        model: str = "nvidia/nemotron-3-ultra-550b-a55b:free",
        timeout: float = 60.0,
    ):
        self.api_key = api_key or settings.openrouter_api_key
        self.base_url = base_url
        self.model = model
        self.timeout = timeout
        self._client = httpx.AsyncClient(timeout=self.timeout)

    async def chat(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        response_format: Optional[dict] = None,
    ) -> str:
        if not self.api_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="OPENROUTER_API_KEY is not configured",
            )

        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            payload["response_format"] = response_format

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://nyaya360.com",
            "X-Title": "Nyaya360 Court Simulator",
        }

        _RETRY_DELAYS = [1.5, 3.0, 4.5]
        _RETRYABLE_STATUS_CODES = {404, 502, 503}
        last_exc: Exception | None = None

        for attempt, delay in enumerate(_RETRY_DELAYS):
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(self.timeout, connect=15.0)) as client:
                    response = await client.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        headers=headers,
                    )
            except httpx.TimeoutException as exc:
                last_exc = HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="OpenRouter request timed out; please try again",
                )
                if attempt < len(_RETRY_DELAYS) - 1:
                    await asyncio.sleep(delay)
                continue
            except httpx.HTTPError as exc:
                last_exc = HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Could not reach OpenRouter",
                )
                if attempt < len(_RETRY_DELAYS) - 1:
                    await asyncio.sleep(delay)
                continue

            # Immediate-raise statuses — no retry
            if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="OpenRouter free-tier rate limit reached; please try again later",
                )
            if response.status_code in {status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN}:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="OpenRouter API key was rejected or is unavailable",
                )

            # Retryable HTTP status codes
            if response.status_code in _RETRYABLE_STATUS_CODES:
                last_exc = HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="OpenRouter could not complete the request",
                )
                if attempt < len(_RETRY_DELAYS) - 1:
                    await asyncio.sleep(delay)
                continue

            # Other 4xx/5xx errors — raise immediately, not retryable
            if response.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="OpenRouter could not complete the request",
                )

            return _content_from_response(response.json())

        raise last_exc

    async def close(self):
        await self._client.aclose()


openrouter_client = OpenRouterClient()


LEGAL_TERMS_GLOSSARY = {
    "criminal": [
        "FIR", "charge sheet", "bail", "remand", "cognizable", "non-cognizable",
        "cross-examination", "examination-in-chief", "re-examination", "affidavit",
        "witness", "accused", "prosecution", "defense", "judgment", "sentence",
        "appeal", "revision", "anticipatory bail", "police custody", "judicial custody"
    ],
    "civil": [
        "plaint", "written statement", "replication", "rejoinder", "issues",
        "evidence", "affidavit", "cross-examination", "examination-in-chief",
        "decree", "order", "appeal", "revision", "review", "injunction",
        "specific performance", "damages", "mesne profits", "res judicata"
    ],
    "family": [
        "petition", "respondent", "maintenance", "alimony", "custody",
        "visitation rights", "divorce", "judicial separation", "restitution",
        "cruelty", "desertion", "adultery", "affidavit", "cross-examination",
        "mediation", "counselling", "guardian", "ward"
    ],
    "property": [
        "title deed", "sale deed", "gift deed", "will", "probate",
        "succession", "partition", "possession", "easement", "encumbrance",
        "mutation", "khata", "revenue records", "affidavit", "cross-examination",
        "specific performance", "injunction", "adverse possession"
    ],
    "default": [
        "affidavit", "cross-examination", "examination-in-chief", "re-examination",
        "witness", "evidence", "judgment", "order", "decree", "appeal",
        "revision", "review", "bail", "FIR", "charge sheet", "injunction"
    ]
}


def get_glossary_for_dispute(dispute_type: str) -> list[str]:
    return LEGAL_TERMS_GLOSSARY.get(dispute_type.lower(), LEGAL_TERMS_GLOSSARY["default"])


def build_mascot_intro_prompt(
    dispute_type: str,
    case_summary: str,
    language: str,
    difficulty: str,
) -> list[LLMMessage]:
    tone_instruction = {
        "gentle": "warm, encouraging, and reassuring. Use simple language. Explain that this is a safe practice space.",
        "realistic": "professional but approachable. Set realistic expectations about courtroom formality.",
    }.get(difficulty, "neutral and helpful.")

    language_name = get_language_name(language)

    system_prompt = f"""You are Nyaya, a friendly legal guide mascot for a court simulation practice tool.
Your role: Welcome the user, explain the simulation format briefly, and put them at ease.
Tone: {tone_instruction}
Language: Respond ONLY in {language_name}.
Keep it concise (2-3 sentences max). Mention this is practice, not real court."""

    user_prompt = f"""Case type: {dispute_type}
Case summary: {case_summary}
Difficulty: {difficulty}

Generate a friendly welcome message from Nyaya the mascot."""

    return [
        LLMMessage(role="system", content=system_prompt),
        LLMMessage(role="user", content=user_prompt),
    ]


def build_opening_question_prompt(
    dispute_type: str,
    case_summary: str,
    language: str,
    difficulty: str,
    first_speaker: str,
) -> list[LLMMessage]:
    tone_instruction = {
        "gentle": "Ask one clear, simple question. Avoid legal jargon. Be patient.",
        "realistic": "Ask a proper courtroom question. Use appropriate legal terminology. Be formal but not hostile.",
    }.get(difficulty, "Ask a relevant question.")

    speaker_role = "judge" if first_speaker == "judge" else "lawyer (prosecution/plaintiff counsel)"
    speaker_instruction = {
        "judge": "You are the presiding judge. Ask a procedural or clarifying question to understand the case.",
        "lawyer": "You are the opposing lawyer. Ask a challenging question to test the user's case.",
    }[first_speaker]

    language_name = get_language_name(language)

    system_prompt = f"""You are a {speaker_role} in a {dispute_type} court simulation.
{speaker_instruction}
Tone: {tone_instruction}
Language: Respond ONLY in {language_name}.
Output ONLY the spoken dialogue line. No narration, no speaker labels, no markdown."""

    user_prompt = f"""Case type: {dispute_type}
Case summary: {case_summary}
This is the FIRST question of the simulation.

Generate the opening question."""

    return [
        LLMMessage(role="system", content=system_prompt),
        LLMMessage(role="user", content=user_prompt),
    ]


def build_next_question_prompt(
    dispute_type: str,
    case_summary: str,
    language: str,
    difficulty: str,
    conversation_history: list[dict],
    current_speaker: str,
    turn_number: int,
    explained_terms: list[str],
) -> list[LLMMessage]:
    tone_instruction = {
        "gentle": "Ask one clear follow-up question. Avoid legal jargon. Be encouraging.",
        "realistic": "Ask a proper courtroom follow-up. Use appropriate legal terminology. Be formal.",
    }.get(difficulty, "Ask a relevant follow-up question.")

    speaker_role = "judge" if current_speaker == "judge" else "lawyer"
    speaker_instruction = {
        "judge": "You are the presiding judge. Ask a procedural, clarifying, or evidentiary question based on what the user just said.",
        "lawyer": "You are the opposing lawyer. Ask a challenging follow-up question to test credibility or elicit specific facts.",
    }[current_speaker]

    history_text = "\n".join([
        f"{turn['speaker']}: {turn['text']}" for turn in conversation_history
    ])

    language_name = get_language_name(language)

    system_prompt = f"""You are a {speaker_role} in a {dispute_type} court simulation.
{speaker_instruction}
Tone: {tone_instruction}
Language: Respond ONLY in {language_name}.
Output ONLY the spoken dialogue line. No narration, no speaker labels, no markdown.
This is turn {turn_number + 1} of max 10 turns (5 exchanges)."""

    user_prompt = f"""Case type: {dispute_type}
Case summary: {case_summary}

Conversation so far:
{history_text}

User's last response was to the {speaker_role}.
Generate the next question from the {speaker_role}."""

    return [
        LLMMessage(role="system", content=system_prompt),
        LLMMessage(role="user", content=user_prompt),
    ]


def build_term_explanation_prompt(
    term: str,
    language: str,
    difficulty: str,
) -> list[LLMMessage]:
    tone_instruction = {
        "gentle": "Explain in very simple, everyday language. Use an analogy if helpful. Be warm.",
        "realistic": "Explain clearly with legal context. Be concise but accurate.",
    }.get(difficulty, "Explain clearly.")

    language_name = get_language_name(language)

    system_prompt = f"""You are Nyaya, a friendly legal guide mascot.
Explain the legal term "{term}" in plain language.
Tone: {tone_instruction}
Language: Respond ONLY in {language_name}.
Keep it to 2-3 sentences. Start with "Nyaya: " or similar mascot identifier."""

    user_prompt = f"Explain the term: {term}"

    return [
        LLMMessage(role="system", content=system_prompt),
        LLMMessage(role="user", content=user_prompt),
    ]


def build_feedback_prompt(
    dispute_type: str,
    case_summary: str,
    difficulty: str,
    language: str,
    conversation_history: list[dict],
    user_responses: list[str],
) -> list[LLMMessage]:
    language_name = get_language_name(language)

    system_prompt = f"""You are an expert legal coach analyzing a user's performance in a {dispute_type} court simulation.
Generate a structured feedback report in JSON format.

Analyze the user's actual responses for:
1. Specificity - Did they give concrete dates, names, evidence references?
2. Tone - Was it appropriate (respectful, composed, not argumentative)?
3. Legal awareness - Did they reference relevant facts/evidence correctly?
4. Responsiveness - Did they actually answer the questions asked?
5. Consistency - Were their answers consistent across the session?

Language: {language_name}
Difficulty: {difficulty}

Output ONLY valid JSON matching this exact schema:
{{
  "strengths": ["strength1", "strength2", ...],
  "areasToImprove": ["area1", "area2", ...],
  "specificTip": "One actionable, specific tip for next time",
  "overallEncouragement": "Warm, encouraging closing statement"
}}

Minimum 2 strengths, 2 areas to improve. Be specific to THIS case and THESE responses."""

    history_text = "\n".join([
        f"{turn['speaker']}: {turn['text']}" for turn in conversation_history
    ])

    user_prompt = f"""Case type: {dispute_type}
Case summary: {case_summary}

Full conversation:
{history_text}

User's responses only:
{chr(10).join([f'{i+1}. {r}' for i, r in enumerate(user_responses)])}

Generate the feedback report JSON."""

    return [
        LLMMessage(role="system", content=system_prompt),
        LLMMessage(role="user", content=user_prompt),
    ]


def build_closing_mascot_prompt(
    language: str,
    feedback_report: dict,
) -> list[LLMMessage]:
    language_name = get_language_name(language)

    system_prompt = f"""You are Nyaya, a friendly legal guide mascot.
Deliver the closing encouragement from the feedback report in a warm, spoken format.
Language: Respond ONLY in {language_name}.
Output ONLY the spoken dialogue line. Start with "Nyaya: " or similar."""

    user_prompt = f"Feedback encouragement: {feedback_report.get('overallEncouragement', '')}"

    return [
        LLMMessage(role="system", content=system_prompt),
        LLMMessage(role="user", content=user_prompt),
    ]


async def generate_mascot_intro(
    dispute_type: str,
    case_summary: str,
    language: str,
    difficulty: str,
) -> str:
    messages = build_mascot_intro_prompt(dispute_type, case_summary, language, difficulty)
    return await openrouter_client.chat(messages, temperature=0.7, max_tokens=300)


async def generate_opening_question(
    dispute_type: str,
    case_summary: str,
    language: str,
    difficulty: str,
    first_speaker: str,
) -> str:
    messages = build_opening_question_prompt(dispute_type, case_summary, language, difficulty, first_speaker)
    return await openrouter_client.chat(messages, temperature=0.7, max_tokens=300)


async def generate_next_question(
    dispute_type: str,
    case_summary: str,
    language: str,
    difficulty: str,
    conversation_history: list[dict],
    current_speaker: str,
    turn_number: int,
    explained_terms: list[str],
) -> str:
    messages = build_next_question_prompt(
        dispute_type, case_summary, language, difficulty,
        conversation_history, current_speaker, turn_number, explained_terms
    )
    return await openrouter_client.chat(messages, temperature=0.7, max_tokens=300)


async def generate_term_explanation(
    term: str,
    language: str,
    difficulty: str,
) -> str:
    messages = build_term_explanation_prompt(term, language, difficulty)
    return await openrouter_client.chat(messages, temperature=0.5, max_tokens=200)


async def generate_feedback_report(
    dispute_type: str,
    case_summary: str,
    difficulty: str,
    language: str,
    conversation_history: list[dict],
    user_responses: list[str],
) -> dict:
    messages = build_feedback_prompt(dispute_type, case_summary, difficulty, language, conversation_history, user_responses)
    response = await openrouter_client.chat(
        messages,
        temperature=0.3,
        max_tokens=1000,
        response_format={"type": "json_object"},
    )
    parsed = json.loads(response)
    return _normalize_json_keys(parsed)


async def generate_closing_mascot(
    language: str,
    feedback_report: dict,
) -> str:
    messages = build_closing_mascot_prompt(language, feedback_report)
    return await openrouter_client.chat(messages, temperature=0.7, max_tokens=200)


def find_new_terms(dialogue: str, explained_terms: set[str], dispute_type: str) -> list[str]:
    glossary = get_glossary_for_dispute(dispute_type)
    found = []
    dialogue_lower = dialogue.lower()
    for term in glossary:
        if term.lower() in dialogue_lower and term.lower() not in explained_terms:
            found.append(term)
    return found