"""Legal DNA: turn a story into structured facts. Rules first, AI on top when available."""
from __future__ import annotations

import re
from datetime import date

from app.services import ai
from app.services.kb import CATEGORIES, STATES, parse_iso
from app.services.textparse import find_amounts, find_claimant, find_dates, find_place, find_respondent, score_categories, split_sentences

FIELDS = ("summary", "claimant", "respondent", "amount", "state", "city", "incident_date")


def detect_language(text: str) -> str:
    if len(re.findall(r"[\u0980-\u09ff]", text)) > 10:
        return "bn"
    if len(re.findall(r"[\u0900-\u097f]", text)) > 10:
        return "hi"
    words = set(re.findall(r"[a-z]+", text.lower()))
    if len(words & {"mera", "meri", "mere", "hai", "nahi", "nahin", "kya", "maine", "mujhe", "raha", "rahe", "kar", "diya", "liya", "paise", "aur", "unhone", "usne"}) >= 3:
        return "hinglish"
    return "en"


# Answers already given in the story, so people are not asked twice: (category, question, answer, pattern)
_IMPLIED = (
    ("tenancy", "vacated", "Yes", r"\b(moved out|vacated|left the (flat|house|room)|returned the keys)\b"),
    ("tenancy", "being_evicted", "Yes", r"\b(lock(ed|ing) me out|throw(ing|n)? me out|forc(ed|ing) me (out|to (leave|vacate))|cut (off )?(the |my )?(water|electricity|power))\b"),
    ("employment", "employment_status", "I resigned", r"\b(i resigned|my resignation|i quit)\b"),
    ("employment", "employment_status", "I was removed", r"\b(terminated me|fired me|was (fired|terminated)|laid (me )?off|asked me to leave)\b"),
    ("online_fraud", "payment_mode", "UPI", r"\b(upi|gpay|google pay|phonepe|paytm|qr code)\b"),
    ("property", "is_builder", "Yes", r"\bbuilder|developer\b"),
    ("money_recovery", "msme", "Yes", r"\b(udyam|msme registered)\b"),
    ("harassment", "intimate_images", "Yes", r"\b(private|intimate|nude|morphed) (photo|picture|video|image)s?\b"),
)


def implied_answers(category: str, story: str) -> dict:
    out: dict[str, str] = {}
    for cat, question, answer, pattern in _IMPLIED:
        if cat == category and question not in out and re.search(pattern, story, re.I):
            out[question] = answer
    return out


def from_rules(story: str) -> dict:
    ranked = score_categories(story)
    dates = find_dates(story)
    past = [d for _, d, _ in dates if d <= date.today()]
    city, state = find_place(story)
    amounts = find_amounts(story)
    sentences = split_sentences(story)
    events = []
    for sentence in sentences:
        found = find_dates(sentence)
        if found:
            events.append({"date": found[0][1].isoformat(), "text": sentence[:300]})
    events.sort(key=lambda e: e["date"])
    summary = " ".join(sentences[:2])
    if len(summary) > 280:
        summary = summary[:277].rsplit(" ", 1)[0] + "..."
    return {
        "category": ranked[0][0] if ranked else "other",
        "summary": summary, "claimant": find_claimant(story), "respondent": find_respondent(story),
        "amount": max(amounts) if amounts else None, "state": state, "city": city,
        "incident_date": max(past).isoformat() if past else "", "events": events[:20],
        "alternatives": [k for k, _ in ranked[1:3]]}


_PROMPT = """Extract structured facts from a person's account of a legal problem. The account may be in English, Hindi, Bengali or Hinglish.
JSON keys:
"category": one of {cats}
"summary": two short neutral sentences in {lang}
"claimant": the storyteller's own name, or ""
"respondent": name of the person or business they have the problem with, or ""
"amount": rupees in dispute as a number, or null
"state": Indian state name in English, or ""
"city": city name in English, or ""
"incident_date": YYYY-MM-DD of the main problem (when money became due, or the harm happened), or ""
"events": list of {{"date": "YYYY-MM-DD or empty", "text": "what happened, in {lang}"}} in date order
Today is {today}. Leave anything not stated empty. Do not guess."""


def extract(story: str, language: str = "auto") -> dict:
    """Returns facts with `sources`: where each value came from ("text" rules, or "ai")."""
    language = language if language in ai.LANGUAGES else detect_language(story)
    facts = from_rules(story)
    sources = {k: "text" for k in FIELDS if facts.get(k)}
    method = "rules"
    try:
        reply = ai.ask_json(_PROMPT.format(cats=", ".join(CATEGORIES), lang=ai.LANGUAGES[language], today=date.today()), story)
        method = "ai"
        if reply.get("category") in CATEGORIES:
            facts["category"] = reply["category"]
        for key in ("summary", "claimant", "respondent", "city"):
            if value := ai.clean(reply.get(key), 400 if key == "summary" else 120):
                facts[key], sources[key] = value, "ai"
        if reply.get("state") in STATES:
            facts["state"], sources["state"] = reply["state"], "ai"
        # Figures and dates must actually appear in the story: never accept an invented one.
        seen = find_amounts(story)
        value = reply.get("amount")
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 and (not seen or value in seen or value == sum(seen)):
            facts["amount"], sources["amount"] = float(value), "ai"
        day = parse_iso(reply.get("incident_date"))
        if day and day <= date.today() and (not facts["incident_date"] or day in [d for _, d, _ in find_dates(story)]):
            facts["incident_date"], sources["incident_date"] = day.isoformat(), "ai"
        events = []
        for e in reply.get("events") or []:
            if isinstance(e, dict) and (text := ai.clean(e.get("text"), 300)):
                d = parse_iso(e.get("date"))
                events.append({"date": d.isoformat() if d else "", "text": text})
        if events:
            facts["events"] = events[:20]
    except ai.AIUnavailable:
        pass
    facts.update(language=language, sources=sources, method=method, answers=implied_answers(facts["category"], story))
    return facts


def completeness(facts: dict) -> dict:
    """What we know, what is missing, and why each missing item matters."""
    why = {"respondent": "You need a name to send a notice or name someone in a complaint.",
           "amount": "It decides the forum, the fee and what you can ask for.",
           "state": "Rent, court fee and labour rules change by state.",
           "incident_date": "Legal time limits are counted from this date.",
           "claimant": "It appears on every notice and complaint."}
    label = {"respondent": "Who the problem is with", "amount": "Amount involved", "state": "State", "incident_date": "When the problem happened", "claimant": "Your name"}
    cat = CATEGORIES[facts["category"]]
    needed = [k for k in why if not (cat.sensitive and k == "amount")]
    missing = [{"field": k, "label": label[k], "why": why[k]} for k in needed if not facts.get(k)]
    answers = facts.get("answers") or {}
    questions = [{"id": q.id, "text": q.text, "why": q.why, "type": q.type, "options": list(q.options), "answer": answers.get(q.id, "")} for q in cat.questions]
    answered = sum(1 for q in questions if q["answer"])
    total = len(needed) + len(questions)
    return {"missing": missing, "questions": questions, "percent": round(100 * (len(needed) - len(missing) + answered) / total) if total else 100}
