"""Court Simulator sessions."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import current_user, limit, optional_user
from app.models import Case, CourtSession, User
from app.services import court
from app.services.textparse import inr

router = APIRouter(prefix="/api/court", tags=["court"])


def _view(s: CourtSession) -> dict:
    return {"id": s.id, "kind": s.category, "label": court.TYPES[s.category][0], "room": court.TYPES[s.category][1], "court": court.COURTS[s.category],
            "place": court.place(s.turns[0].get("city", "") if s.turns else ""), "lawyer": court.LAWYERS.get(s.category, "Other side's lawyer"), "note": court.NOTES.get(s.category, ""), "difficulty": s.difficulty, "language": s.language, "turns": [{k: v for k, v in t.items() if k not in ("city", "nervous")} for t in s.turns],
            "feedback": s.feedback, "nervous": {"before": s.turns[0].get("nervous") if s.turns else None, "after": (s.feedback or {}).get("nervous")}, "ended": bool(s.turns and s.turns[-1].get("end")) or s.feedback is not None, "answered": sum(t["who"] == "you" for t in s.turns), "rounds": court.ROUNDS, "created_at": s.created_at.isoformat() + "Z"}


class NewSession(BaseModel):
    kind: Literal["", "consumer", "tenancy", "employment", "money", "cheque", "criminal", "accused", "sensitive"] = ""  # empty: choose from the case
    city: str = Field(default="", max_length=60)
    difficulty: Literal["gentle", "standard", "tough"] = "gentle"
    language: Literal["en", "hi", "bn"] = "en"
    summary: str = Field(default="", max_length=3000)
    case_id: str | None = Field(default=None, max_length=32)
    nervous: int | None = Field(default=None, ge=1, le=5)  # how the person feels about court, before practising


@router.post("/sessions", status_code=201, dependencies=[limit("court", 20, 3600)])
def start(body: NewSession, user: User = Depends(current_user), db: Session = Depends(get_db)):
    kind, summary, city = body.kind or "consumer", body.summary.strip(), body.city
    if body.case_id:
        case = db.get(Case, body.case_id)
        if case is None or case.user_id != user.id:
            raise HTTPException(404, "Case not found.")
        f = case.facts
        kind, city = body.kind or court.type_for(case.category), city or f.get("city") or f.get("state") or ""
        summary = f"{f.get('summary') or case.story[:800]} Other side: {f.get('respondent') or 'not named'}. Amount: {inr(f['amount']) if f.get('amount') else 'not stated'}. Date: {f.get('incident_date') or 'not stated'}. Files: {', '.join(e.filename for e in case.evidence[:10]) or 'none'}."
    if len(summary) < 10:
        raise HTTPException(422, "Describe your case in a sentence or two, or choose a saved case.")
    session = CourtSession(user_id=user.id, category=kind, difficulty=body.difficulty, language=body.language, summary=summary, turns=[court.opening(body.language, kind, court.place(city)["city"], body.nervous)])
    db.add(session)
    db.commit()
    return _view(session)


def _own(session_id: str, user: User | None = Depends(optional_user), db: Session = Depends(get_db)) -> CourtSession:
    session = db.get(CourtSession, session_id)
    if user is None or session is None or session.user_id != user.id:
        raise HTTPException(404, "Practice session not found.")
    return session


@router.get("/sessions")
def history(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    rows = db.query(CourtSession).filter_by(user_id=user.id).order_by(CourtSession.created_at.desc()).limit(20).all() if user else []
    return {"sessions": [{k: v for k, v in _view(s).items() if k not in ("turns", "feedback")} | {"overall": (s.feedback or {}).get("overall")} for s in rows]}


@router.get("/sessions/{session_id}")
def get_session(session: CourtSession = Depends(_own)):
    return _view(session)


class Answer(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/sessions/{session_id}/answer", dependencies=[limit("court-turn", 120, 3600)])
def answer(body: Answer, session: CourtSession = Depends(_own), db: Session = Depends(get_db)):
    if _view(session)["ended"]:
        raise HTTPException(409, "This hearing is over. See your feedback or start again.")
    turns = [*session.turns, {"who": "you", "text": body.text.strip()}]
    session.turns = [*turns, court.next_turn(session.category, session.difficulty, session.language, session.summary, turns)]
    db.commit()
    return _view(session)


@router.post("/sessions/{session_id}/feedback", dependencies=[limit("court-feedback", 30, 3600)])
def feedback(session: CourtSession = Depends(_own), db: Session = Depends(get_db)):
    if not any(t["who"] == "you" for t in session.turns):
        raise HTTPException(409, "Answer at least one question first.")
    if session.feedback is None:
        session.feedback = court.feedback(session.category, session.language, session.summary, session.turns)
        db.commit()
    return _view(session)


class Feeling(BaseModel):
    level: int = Field(ge=1, le=5)


@router.post("/sessions/{session_id}/nervous")
def nervous(body: Feeling, session: CourtSession = Depends(_own), db: Session = Depends(get_db)):
    """How the person feels after the hearing."""
    if session.feedback is None:
        raise HTTPException(409, "Finish the hearing first.")
    session.feedback = {**session.feedback, "nervous": body.level}
    db.commit()
    return _view(session)


@router.delete("/sessions/{session_id}")
def delete(session: CourtSession = Depends(_own), db: Session = Depends(get_db)):
    db.delete(session)
    db.commit()
    return {"ok": True}
