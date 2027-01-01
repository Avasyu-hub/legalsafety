"""Saath: find others with a problem with the same person or company, and act together."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import CaseAccess, case_access, file_response, hit, limit, signed_in_user
from app.models import Case, ConfirmedEmail, Document, SaathBlock, SaathConsent, SaathEntry, SaathMessage, SaathReport, User, now
from app.routers.cases import document_view, full_view
from app.services import documents, mailer, saath, store

router = APIRouter(prefix="/api/saath/{case_id}", tags=["saath"])


def own_case(access: CaseAccess = Depends(case_access)) -> Case:
    case = access.require("owner")
    if not get_settings().saath_enabled or not saath.allowed(case):
        raise HTTPException(404, "Saath is not used for this kind of case.")
    return case


def my_entry(case: Case = Depends(own_case), _user: User = Depends(signed_in_user), db: Session = Depends(get_db)) -> SaathEntry:
    entry = saath.entry_for(db, case.id)
    if entry is None:
        raise HTTPException(409, "Join Saath with this case first.")
    return entry


def _other(db: Session, entry: SaathEntry, person_id: str) -> SaathEntry:
    other = db.get(SaathEntry, person_id)
    if other is None or other.group_id != entry.group_id or other.id == entry.id:
        raise HTTPException(404, "That person is no longer here.")
    return other


def _tell(db: Session, tasks: BackgroundTasks, cases: list[Case]) -> None:
    # Says nothing about the case, because someone else may read this person's email.
    for email, case_id in saath.people_to_email(db, cases):
        tasks.add_task(mailer.send, email, "You have an update in JurisPath",
                       f"There is something new for you. Sign in to see it:\n\n{get_settings().app_url.rstrip('/')}/case/{case_id}#saath\n\nYou can turn these emails off in My account.")


@router.get("")
def state(access: CaseAccess = Depends(case_access), case: Case = Depends(own_case), db: Session = Depends(get_db)):
    if entry := saath.entry_for(db, case.id):
        return saath.view(db, entry)
    user = db.get(User, access.case.user_id)
    return {"joined": False, "signed_in": not user.is_guest, "confirm_email": bool(get_settings().email_enabled and not user.is_guest and db.get(ConfirmedEmail, user.id) is None),
            "email": user.email, "suggestions": saath.suggestions(case)}


class Join(BaseModel):
    phone: str = Field(default="", max_length=30)
    upi: str = Field(default="", max_length=100)
    gst: str = Field(default="", max_length=25)
    honest: Literal[True]


@router.post("/join", status_code=201)
def join(body: Join, tasks: BackgroundTasks, case: Case = Depends(own_case), user: User = Depends(signed_in_user), db: Session = Depends(get_db)):
    if db.get(SaathBlock, user.id):
        raise HTTPException(403, "Your account cannot use Saath. Please contact support if you think this is a mistake.")
    if get_settings().email_enabled and db.get(ConfirmedEmail, user.id) is None:
        raise HTTPException(403, "Please confirm your email address first.")
    if saath.entry_for(db, case.id):
        raise HTTPException(409, "This case has already joined.")
    details = []
    for kind in saath.LABELS:
        if raw := getattr(body, kind).strip():
            value = saath.clean(kind, raw)
            if value is None:
                raise HTTPException(422, {"phone": "That phone number does not look right. Use 10 digits, or the full landline number.", "upi": "That UPI ID does not look right. It should look like name@bank.",
                                          "gst": "That GST number does not look right. It has 15 letters and digits; check each one."}[kind])
            details.append((kind, value))
    if not details:
        raise HTTPException(422, "Enter at least one: their phone number, UPI ID or GST number.")
    if saath.own_other_case(db, case, [code for kind, value in details for _, code, _ in saath.codes(kind, value)]):
        raise HTTPException(409, "You have already joined with another case about the same person.")
    hit(f"saath-join:{user.id}", 6, 86400)  # so that this cannot be used to look people up
    entry, others = saath.join(db, case, details)
    _tell(db, tasks, others)
    return saath.view(db, entry)


@router.delete("")
def leave(entry: SaathEntry = Depends(my_entry), db: Session = Depends(get_db)):
    saath.leave(db, entry.case_id)
    db.commit()
    return {"ok": True}


# --- Agreeing to share ---------------------------------------------------------------------------

class Card(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    contact: str = Field(min_length=5, max_length=200)
    place: str = Field(default="", max_length=120)
    amount: float | None = Field(default=None, ge=0, le=1e11)
    date: str = Field(default="", max_length=10)
    text: str = Field(min_length=5, max_length=1500)
    files: list[str] = Field(default=[], max_length=80)
    share_with: list[str] = Field(default=[], max_length=saath.GROUP_LIMIT)


@router.put("/card")
def save_card(body: Card, tasks: BackgroundTasks, case: Case = Depends(own_case), entry: SaathEntry = Depends(my_entry), db: Session = Depends(get_db)):
    """Save what I share, and agree to share it with the people named in `share_with`."""
    if body.date:
        try:
            date.fromisoformat(body.date)
        except ValueError as exc:
            raise HTTPException(422, "Please enter a valid date.") from exc
    others = [_other(db, entry, i) for i in dict.fromkeys(body.share_with)]
    mine = {e.id for e in case.evidence}
    entry.card = {**{k: v.strip() if isinstance(v, str) else v for k, v in body.model_dump(exclude={"share_with", "files"}).items()}, "files": [f for f in body.files if f in mine]}
    already = {r.to_id for r in db.query(SaathConsent).filter_by(from_id=entry.id)}
    fresh = [o for o in others if o.id not in already]
    for other in fresh:
        db.add(SaathConsent(from_id=entry.id, to_id=other.id))
    db.commit()
    _tell(db, tasks, [db.get(Case, o.case_id) for o in fresh])
    return saath.view(db, entry)


@router.delete("/people/{person_id}")
def stop_sharing(person_id: str, entry: SaathEntry = Depends(my_entry), db: Session = Depends(get_db)):
    db.query(SaathConsent).filter_by(from_id=entry.id, to_id=_other(db, entry, person_id).id).delete()
    db.commit()
    return saath.view(db, entry)


@router.get("/people/{person_id}/files/{file_id}")
def shared_file(person_id: str, file_id: str, entry: SaathEntry = Depends(my_entry), db: Session = Depends(get_db)):
    person = next((p for p in saath.partners(db, entry) if p.id == person_id), None)
    item = next((e for e in saath.shared_files(db, person) if e.id == file_id), None) if person else None
    if item is None:
        raise HTTPException(404, "File not found.")
    return file_response(store.load_blob(db, item.blob_id), item.filename, item.mime, inline=True)


class Report(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)


@router.post("/people/{person_id}/report", status_code=201, dependencies=[limit("saath-report", 10, 3600)])
def report(person_id: str, body: Report, entry: SaathEntry = Depends(my_entry), user: User = Depends(signed_in_user), db: Session = Depends(get_db)):
    other = _other(db, entry, person_id)
    db.add(SaathReport(user_id=db.get(Case, other.case_id).user_id, reporter_id=user.id, reason=body.reason.strip()))
    db.query(SaathConsent).filter_by(from_id=entry.id, to_id=other.id).delete()
    db.commit()
    return saath.view(db, entry)


# --- Talking and acting together -----------------------------------------------------------------

class Message(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@router.post("/messages", status_code=201, dependencies=[limit("saath-message", 120, 3600)])
def say(body: Message, entry: SaathEntry = Depends(my_entry), db: Session = Depends(get_db)):
    if not body.text.strip():
        raise HTTPException(422, "Please write a message.")
    if db.query(SaathEntry).filter_by(group_id=entry.group_id).count() < 2:
        raise HTTPException(409, "Nobody else is here yet.")
    db.add(SaathMessage(group_id=entry.group_id, entry_id=entry.id, text=body.text.strip(), created_at=now()))
    db.commit()
    return saath.view(db, entry)


@router.post("/joint", status_code=201, dependencies=[limit("document", 40, 3600)])
def joint_document(access: CaseAccess = Depends(case_access), case: Case = Depends(own_case), entry: SaathEntry = Depends(my_entry), db: Session = Depends(get_db)):
    """One paper for everyone who has agreed. It is saved as a draft in my own case."""
    partners = saath.partners(db, entry)
    if not partners or not entry.card:
        raise HTTPException(409, "First agree to share names with at least one person.")
    if len(case.documents) >= 40:
        raise HTTPException(409, "This case already has 40 documents. Please delete some first.")
    people = [{**p.card, "files": [e.filename for e in saath.shared_files(db, p)]} for p in [entry, *partners]]
    title, text = documents.joint(case.category, case.facts, people)
    doc = Document(case_id=case.id, kind="joint", title=title, body=text)
    db.add(doc)
    store.log_event(db, case, "system", f"Draft created: {title}")
    db.commit()
    db.refresh(case)
    return {"added": document_view(doc), "case": full_view(db, access)}
