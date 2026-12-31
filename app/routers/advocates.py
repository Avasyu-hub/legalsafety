"""Advocate Connect. Shows only basic enrolment facts: Bar Council rules bar advertising, ratings and touting."""
from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import current_user, limit, optional_user, signed_in_user
from app.models import AdvocateProfile, Case, HelpRequest, User
from app.services.kb import CATEGORIES, STATES


def _enabled() -> None:
    if not get_settings().advocate_directory_enabled:
        raise HTTPException(404, "The advocate directory is not open yet.")


router = APIRouter(prefix="/api/advocates", tags=["advocates"], dependencies=[Depends(_enabled)])


def profile_view(p: AdvocateProfile, private: bool = False) -> dict:
    data = {"id": p.user_id, "full_name": p.full_name, "enrolment_no": p.enrolment_no, "bar_council": p.bar_council, "state": p.state, "city": p.city,
            "areas": [CATEGORIES[a].label for a in p.areas.split(",") if a in CATEGORIES], "languages": p.languages}
    return data | ({"status": p.status, "review_note": p.review_note, "area_keys": [a for a in p.areas.split(",") if a]} if private else {})


@router.get("")
def directory(state: str = "", area: str = "", db: Session = Depends(get_db)):
    query = db.query(AdvocateProfile).filter_by(status="verified")
    if state:
        query = query.filter_by(state=state)
    rows = [p for p in query.order_by(AdvocateProfile.city, AdvocateProfile.full_name).limit(300) if not area or area in p.areas.split(",")]
    return {"advocates": [profile_view(p) for p in rows], "total": len(rows)}


class Application(BaseModel):
    full_name: str = Field(min_length=3, max_length=120)
    enrolment_no: str = Field(min_length=4, max_length=60)
    bar_council: str = Field(min_length=4, max_length=80)
    state: str
    city: str = Field(min_length=2, max_length=80)
    areas: list[str] = Field(min_length=1, max_length=11)
    languages: str = Field(default="", max_length=200)
    declaration: bool


@router.post("/apply", status_code=201, dependencies=[limit("apply", 5, 3600)])
def apply(body: Application, user: User = Depends(signed_in_user), db: Session = Depends(get_db)):
    if not body.declaration:
        raise HTTPException(422, "Please confirm that you are enrolled and currently allowed to practise.")
    if body.state not in STATES:
        raise HTTPException(422, "Please choose a state from the list.")
    if not re.search(r"\d", body.enrolment_no):
        raise HTTPException(422, "Please enter your full enrolment number, for example D/1234/2015.")
    clash = db.query(AdvocateProfile).filter(AdvocateProfile.enrolment_no == body.enrolment_no.strip().upper(), AdvocateProfile.user_id != user.id).first()
    if clash:
        raise HTTPException(409, "That enrolment number is already registered. Contact support if this is a mistake.")
    profile = db.get(AdvocateProfile, user.id) or AdvocateProfile(user_id=user.id)
    profile.full_name, profile.enrolment_no, profile.bar_council = body.full_name.strip(), body.enrolment_no.strip().upper(), body.bar_council.strip()
    profile.state, profile.city, profile.languages = body.state, body.city.strip(), body.languages.strip()
    profile.areas = ",".join(a for a in body.areas if a in CATEGORIES)
    profile.status, profile.review_note = "pending", ""  # any change is checked again
    if user.role == "advocate":
        user.role = "citizen"
    db.add(profile)
    db.commit()
    return profile_view(profile, private=True)


def request_view(r: HelpRequest, db: Session, for_advocate: bool) -> dict:
    case = db.get(Case, r.case_id) if r.case_id else None
    other = db.get(AdvocateProfile, r.advocate_id)
    open_access = r.status == "accepted"
    return {"id": r.id, "status": r.status, "message": r.message, "reply": r.reply, "created_at": r.created_at.isoformat() + "Z", "advocate": other.full_name if other else "",
            "contact": r.contact if not for_advocate or open_access else "Shown after you accept", "case_label": CATEGORIES[case.category].label if case else "",
            "case_id": r.case_id if case and (not for_advocate or open_access) else None}


@router.get("/me")
def my_desk(user: User = Depends(signed_in_user), db: Session = Depends(get_db)):
    profile = db.get(AdvocateProfile, user.id)
    rows = db.query(HelpRequest).filter_by(advocate_id=user.id).order_by(HelpRequest.created_at.desc()).limit(200).all() if user.role == "advocate" else []
    return {"profile": profile_view(profile, private=True) if profile else None, "requests": [request_view(r, db, True) for r in rows]}


class NewRequest(BaseModel):
    message: str = Field(min_length=10, max_length=2000)
    contact: str = Field(min_length=5, max_length=200)
    case_id: str | None = Field(default=None, max_length=32)


@router.post("/{advocate_id}/requests", status_code=201, dependencies=[limit("help", 10, 3600)])
def ask_help(advocate_id: str, body: NewRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.get(AdvocateProfile, advocate_id)
    if profile is None or profile.status != "verified":
        raise HTTPException(404, "Advocate not found.")
    if advocate_id == user.id:
        raise HTTPException(422, "You cannot send a request to yourself.")
    if body.case_id:
        case = db.get(Case, body.case_id)
        if case is None or case.user_id != user.id:
            raise HTTPException(404, "Case not found.")
    if db.query(HelpRequest).filter_by(user_id=user.id, advocate_id=advocate_id, status="pending").first():
        raise HTTPException(409, "You already have a request waiting with this advocate.")
    row = HelpRequest(user_id=user.id, advocate_id=advocate_id, case_id=body.case_id, message=body.message.strip(), contact=body.contact.strip())
    db.add(row)
    db.commit()
    return request_view(row, db, False)


@router.get("/requests")
def my_requests(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    rows = db.query(HelpRequest).filter_by(user_id=user.id).order_by(HelpRequest.created_at.desc()).all() if user else []
    return {"requests": [request_view(r, db, False) for r in rows]}


class Decision(BaseModel):
    status: Literal["accepted", "declined", "closed"]
    reply: str = Field(default="", max_length=1000)


@router.patch("/requests/{request_id}")
def decide(request_id: str, body: Decision, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    row = db.get(HelpRequest, request_id)
    if user is None or row is None or user.id not in (row.advocate_id, row.user_id):
        raise HTTPException(404, "Request not found.")
    if user.id == row.user_id and user.id != row.advocate_id:
        if body.status != "closed":
            raise HTTPException(403, "Only the advocate can accept or decline.")
    elif user.role != "advocate":
        raise HTTPException(403, "Your advocate profile is waiting for verification.")
    elif row.status in ("closed", "declined"):
        raise HTTPException(409, "This request is already finished.")
    row.status = body.status
    if body.reply and user.id == row.advocate_id:
        row.reply = body.reply.strip()
    db.commit()
    return request_view(row, db, user.id == row.advocate_id)
