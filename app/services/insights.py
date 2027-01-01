"""Rights Radar, Justice Router, ClaimCheck, readiness and next best action. Pure functions."""
from __future__ import annotations

import re
from datetime import date

from app.services import facts as facts_service
from app.services.kb import APPLIES, CATEGORIES, DEPENDS, EVIDENCE_KINDS, LIMIT, Forum
from app.services.textparse import inr, nice

PREFERENCES = {"balanced": (1, 1, 1, 1), "cheapest": (3, 1, 1, .5), "fastest": (1, 3, 1, .5), "easiest": (1, 1, 3, .5), "strongest": (.5, .5, .5, 3)}


def rights(facts: dict) -> list[dict]:
    out = []
    for right in CATEGORIES[facts["category"]].rights:
        status = right.status(facts) if callable(right.status) else right.status
        if status:
            out.append({"title": right.title, "law": right.law, "text": right.text, "status": status})
    return sorted(out, key=lambda r: (APPLIES, DEPENDS, LIMIT).index(r["status"]))


def _forum(forum: Forum, score: float, reason: str) -> dict:
    return {"id": forum.id, "name": forum.name, "about": forum.about, "link": forum.link, "reason": reason,
            "scores": {"cost": forum.cost, "speed": forum.speed, "ease": forum.ease, "power": forum.power},
            "cost_note": forum.cost_note, "time_note": forum.time_note, "score": round(score, 1),
            "steps": [{"title": s.title, "detail": s.detail, "duration": s.duration, "link": s.link, "action": s.action} for s in forum.steps]}


def routes(facts: dict, preference: str = "balanced") -> list[dict]:
    weights = PREFERENCES.get(preference, PREFERENCES["balanced"])
    scored = []
    for forum in CATEGORIES[facts["category"]].forums:
        fit = forum.fits(facts) if forum.fits else (0, "")
        if fit is None:
            continue
        base = sum(w * s for w, s in zip(weights, (forum.cost, forum.speed, forum.ease, forum.power), strict=True)) / sum(weights) * 4
        scored.append(_forum(forum, base + fit[0], fit[1]))
    scored.sort(key=lambda r: -r["score"])
    for i, route in enumerate(scored):
        route["recommended"] = i == 0
        if i == 0 and not route["reason"]:
            route["reason"] = {"balanced": "Best overall balance of cost, speed, effort and strength for your facts.",
                               "cheapest": "Lowest cost for your facts.", "fastest": "Likely the quickest for your facts.",
                               "easiest": "Least effort for your facts.", "strongest": "Has the most power to force an outcome."}[preference if preference in PREFERENCES else "balanced"]
    return scored


def claimcheck(facts: dict, evidence: list) -> dict:
    """Match each point the user must prove with the evidence they have uploaded."""
    have: dict[str, list[str]] = {}
    for item in evidence:
        have.setdefault(item.kind, []).append(item.filename)
    points, got, total, missing = [], 0, 0, []
    for claim in CATEGORIES[facts["category"]].claims:
        proofs = []
        best = sum(p.weight for p in claim.proofs)
        score = sum(p.weight for p in claim.proofs if p.kind in have)
        for p in claim.proofs:
            files = have.get(p.kind, [])
            proofs.append({"kind": p.kind, "label": p.label, "files": files[:5]})
            if not files:
                missing.append((p.weight, p.kind, p.label, claim.text))
        strongest = max(p.weight for p in claim.proofs)
        strong = any(p.kind in have and p.weight == strongest for p in claim.proofs)
        level = "strong" if strong else "partial" if score else "missing"
        got += {"strong": 1.0, "partial": .5, "missing": 0}[level]
        total += 1
        points.append({"id": claim.id, "text": claim.text, "level": level, "proofs": proofs, "score": score, "of": best})
    missing.sort(key=lambda m: -m[0])
    top, seen = [], set()
    for _, kind, label, point in missing:
        if kind not in seen and not any(p["text"] == point and p["level"] == "strong" for p in points):
            seen.add(kind)
            top.append({"kind": kind, "label": label, "for": point})
    return {"points": points, "percent": round(100 * got / total) if total else 0, "missing": top[:5],
            "conflicts": conflicts(facts, evidence)}


def conflicts(facts: dict, evidence: list) -> list[str]:
    """Differences between what the user says and what their documents say."""
    out = []
    claimed = facts.get("amount")
    if claimed:
        for item in evidence:
            amounts = (item.findings or {}).get("amounts") or []
            if item.kind in ("payment", "agreement", "invoice", "cheque") and amounts and claimed not in amounts and round(sum(amounts), 2) != claimed:
                shown = ", ".join(inr(a) for a in amounts[:3])
                out.append(f"You say {inr(claimed)}, but “{item.filename}” shows {shown}. Correct the amount or explain the difference before you send anything.")
    today = date.today().isoformat()
    if (facts.get("incident_date") or "") > today:
        out.append("The date of the problem is in the future. Please check it.")
    return out[:6]


def readiness(facts: dict, check: dict, documents: list, steps: list, has_route: bool) -> dict:
    info = facts_service.completeness(facts)
    parts = [
        {"label": "Facts complete", "value": info["percent"], "weight": 30, "tab": "facts"},
        {"label": "Claims backed by evidence", "value": check["percent"], "weight": 40, "tab": "evidence"},
        {"label": "Route chosen", "value": 100 if has_route else 0, "weight": 15, "tab": "route"},
        {"label": "Document drafted", "value": 100 if documents or not CATEGORIES[facts["category"]].documents else 0, "weight": 15, "tab": "documents"}]
    percent = round(sum(p["value"] * p["weight"] for p in parts) / 100)
    if check["conflicts"]:
        percent = min(percent, 80)
    return {"percent": percent, "label": "Ready to act" if percent >= 80 else "Getting there" if percent >= 45 else "Just started", "parts": parts}


def confidence(facts: dict, check: dict, deadlines: list) -> dict:
    """Should this person get a human? Not a prediction of winning."""
    cat, reasons = CATEGORIES[facts["category"]], []
    level = 0
    answers = facts.get("answers") or {}
    if str(answers.get("safe_now", "")).lower() == "no":
        return {"level": "urgent", "title": "Get help now", "reasons": ["You said you are not safe. Call 112, or 181 for the women's helpline, before anything else."]}
    if cat.sensitive:
        level = 2
        reasons.append("Matters like this go better with support. A free legal aid advocate is available on 15100.")
    if facts["category"] in ("property", "cheque_bounce"):
        level = max(level, 2)
        reasons.append("This type of case has strict procedure, so have an advocate check your papers.")
    if (facts.get("amount") or 0) >= 1_000_000:
        level = max(level, 2)
        reasons.append("The amount is large enough to justify paying for advice.")
    late = [d for d in deadlines if not d.done and d.due_on < date.today()]
    if late:
        level = 2
        reasons.append(f"A time limit may have passed: {late[0].title}.")
    if check["conflicts"]:
        level = max(level, 1)
        reasons.append("Your documents and your account do not fully match yet.")
    if facts["category"] == "other":
        level = max(level, 1)
        reasons.append("We could not place your problem in a common category.")
    if level == 0:
        return {"level": "self", "title": "You can likely handle the first steps yourself", "reasons": ["Common type of dispute with a clear, low-cost first step."]}
    return {"level": "check" if level == 1 else "advocate", "title": "Double-check before you act" if level == 1 else "Talk to an advocate before filing", "reasons": reasons}


def next_action(case, facts: dict, check: dict, deadlines: list) -> dict:
    """The single most useful thing to do now."""
    if case.status == "resolved":
        return {"title": "This case is resolved", "detail": case.outcome or "Well done for seeing it through.", "tab": "overview"}
    if str((facts.get("answers") or {}).get("safe_now", "")).lower() == "no":
        return {"title": "Call 112 or 181 now", "detail": "Your safety comes first. The case will wait.", "link": "tel:112", "tab": "overview", "urgent": True}
    today = date.today()
    soon = sorted((d for d in deadlines if not d.done and 0 <= (d.due_on - today).days <= 7), key=lambda d: d.due_on)
    if soon:
        days = (soon[0].due_on - today).days
        return {"title": soon[0].title, "detail": f"Due {nice(soon[0].due_on)} ({'today' if days == 0 else 'tomorrow' if days == 1 else f'in {days} days'}). {soon[0].basis}", "tab": "timeline", "urgent": days <= 3}
    pending = next((s for s in case.steps if s.done_at is None), None)
    if facts["category"] == "online_fraud" and not case.route_id:
        return {"title": "Call 1930 now", "detail": "Report the fraud straight away. Then choose the cybercrime route below to track the rest.", "link": "tel:1930", "tab": "route", "urgent": True}
    info = facts_service.completeness(facts)
    if info["missing"] and len(info["missing"]) >= 3:
        return {"title": "Fill in the missing facts", "detail": f"Start with: {info['missing'][0]['label'].lower()}. {info['missing'][0]['why']}", "tab": "facts"}
    if not case.route_id:
        return {"title": "Choose your route", "detail": "Compare the options and pick one. You can change it later.", "tab": "route"}
    if check["conflicts"]:
        return {"title": "Fix a mismatch in your evidence", "detail": check["conflicts"][0], "tab": "evidence"}
    if check["missing"] and check["percent"] < 50:
        return {"title": f"Add: {check['missing'][0]['label']}", "detail": f"It helps prove: {check['missing'][0]['for'].lower()}.", "tab": "evidence"}
    if pending:
        return {"title": pending.title, "detail": pending.detail, "link": pending.link, "action": pending.action, "tab": "route"}
    return {"title": "Record the outcome", "detail": "You have finished every step on this route. Mark the case resolved, or choose another route.", "tab": "overview"}


def quick_answer(question: str, case, step: dict) -> str:
    """Plain answers to the most common questions, for when no AI service is available."""
    options = routes(case.facts)
    current = next((r for r in options if r["id"] == case.route_id), options[0])
    stronger = max((r for r in options if r["id"] != current["id"]), key=lambda r: r["scores"]["power"], default=None)
    q = question.lower()

    def asks(pattern: str) -> bool:
        return re.search(pattern, q) is not None
    if asks(r"\b(ignor\w*|no reply|not reply\w*|does ?n.t (reply|respond|answer)|not respond\w*|refus\w*|jawab nahi)\b"):
        text = "Silence does not end your case. Keep proof that your notice was sent and delivered, and wait until the date you gave has passed."
        if stronger:
            text += f" Then move up: {stronger['name']}. {stronger['about']} Cost: {stronger['cost_note']} Time: {stronger['time_note']}"
        return text + " You can switch in the Route and steps tab."
    if asks(r"\b(how long|how many (days|months)|when will|time (does|will)|kitna (time|samay))\b"):
        return "Usual times: " + "; ".join(f"{r['name']}: {r['time_note']}" for r in options) + ". These are typical, not promised. Your own deadlines are in the Dates and history tab."
    if asks(r"\b(cost|fees?|expens\w*|how much (will|do|does)|free|kharch\w*|paisa lagega)\b"):
        return "Usual costs: " + "; ".join(f"{r['name']}: {r['cost_note']}" for r in options) + ". An advocate's fee is extra. Free legal aid may be open to you: call 15100. To compare cost with what you may recover, use “Is it worth it?”."
    if asks(r"\b(lawyer|advocate|vakil|wakil|represent\w*)\b"):
        level = confidence(case.facts, claimcheck(case.facts, case.evidence), [])
        return f"{level['title']}. {' '.join(level['reasons'])} You may speak for yourself in most consumer commissions and at Lok Adalat. For a free advocate, call 15100 or open the Advocates page."
    if asks(r"\b(win|chances?|lose|strong)\b"):
        missing = claimcheck(case.facts, case.evidence)["missing"][:3]
        return "Nobody can honestly promise a result. What you control is your proof." + (f" Most useful to add next: {'; '.join(m['label'] for m in missing)}." if missing else " Your main points already have some proof.") + " See the Evidence tab."
    if asks(r"\b(proof|evidence|documents?|papers?|saboot|sabut)\b"):
        missing = claimcheck(case.facts, case.evidence)["missing"][:5]
        return ("Add these next: " + "; ".join(f"{m['label']} (shows {m['for'][:1].lower()}{m['for'][1:]})" for m in missing) + "." if missing else "Each main point has some proof.") + " Keep the original phone and files."
    if asks(r"\b(what (should|do|can) i do|next step|now what|kya kar\w*|start)\b"):
        return f"{step['title']}. {step['detail']}"
    return ""


def evidence_kind_guess(filename: str, text: str) -> str:
    low = f"{filename} {text[:3000]}".lower()
    tests = (("cheque", ("return memo", "cheque", "dishonour")), ("notice", ("legal notice", "speed post", "consignment", "india post")),
             ("invoice", ("tax invoice", "invoice", "order id", "bill no")), ("agreement", ("agreement", "whereas", "lessor", "lessee", "hereinafter")),
             ("employment", ("payslip", "salary slip", "offer letter", "appointment letter", "employee id")), ("payment", ("upi", "utr", "transaction id", "debited", "credited", "paid to", "neft", "imps", "receipt", "statement")),
             ("report", ("acknowledgement", "complaint no", "fir no", "docket", "job sheet")), ("medical", ("hospital", "diagnosis", "prescription", "clinic")),
             ("title", ("sale deed", "mutation", "registry", "khata", "encumbrance")), ("chat", ("whatsapp", "screenshot", "chat", "last seen", "subject:", "from:")))
    for kind, words in tests:
        if any(w in low for w in words):
            return kind
    return "photo" if filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp", ".mp4", ".mov", ".webm")) else "other"


def kinds() -> dict[str, str]:
    return EVIDENCE_KINDS
