"""Shared persistence helpers for files, cases and accounts."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.crypto import decrypt, encrypt
from app.models import Blob, Case, ConfirmedEmail, CourtSession, Deadline, EmergencyContact, Event, Evidence, HelpRequest, MemoryItem, SosEvent, User
from app.services import deadlines

GUEST_STORAGE, MEMBER_STORAGE = 60 * 1024**2, 400 * 1024**2


def save_blob(db: Session, data: bytes) -> str:
    blob = Blob(data=encrypt(data))
    db.add(blob)
    db.flush()
    return blob.id


def load_blob(db: Session, blob_id: str) -> bytes:
    blob = db.get(Blob, blob_id)
    if blob is None:
        raise HTTPException(404, "That file is no longer available.")
    return decrypt(blob.data)


def drop_blobs(db: Session, ids: list[str | None]) -> None:
    ids = [i for i in ids if i]
    for start in range(0, len(ids), 500):
        db.query(Blob).filter(Blob.id.in_(ids[start:start + 500])).delete(synchronize_session=False)


def check_quota(db: Session, user_id: str, extra: int) -> None:
    used = (db.scalar(select(func.coalesce(func.sum(Evidence.size), 0)).join(Case, Case.id == Evidence.case_id).where(Case.user_id == user_id)) or 0) \
        + (db.scalar(select(func.coalesce(func.sum(MemoryItem.size), 0)).where(MemoryItem.user_id == user_id)) or 0)
    user = db.get(User, user_id)
    cap = GUEST_STORAGE if user is None or user.is_guest else MEMBER_STORAGE
    if used + extra > cap:
        raise HTTPException(413, f"You have used your {cap // 1024**2} MB of storage. "
                            + ("Create a free account for more space, or delete files you do not need." if cap == GUEST_STORAGE else "Delete files you do not need."))


def log_event(db: Session, case: Case, kind: str, text: str) -> None:
    db.add(Event(case_id=case.id, kind=kind, text=text))


def sync_deadlines(db: Session, case: Case) -> None:
    """Rebuild calculated dates when facts change. Keeps the user's own dates and their 'done' ticks."""
    existing = {d.source: d for d in db.query(Deadline).filter(Deadline.case_id == case.id, Deadline.source.like("rule:%"))}
    for item in deadlines.for_facts(case.facts):
        source = f"rule:{item['rule']}"
        row = existing.pop(source, None)
        if row is None:
            db.add(Deadline(user_id=case.user_id, case_id=case.id, source=source, title=item["title"], due_on=item["due_on"], basis=item["basis"], lead_days=item["lead_days"]))
        elif row.due_on != item["due_on"]:
            row.due_on, row.basis, row.title, row.done, row.reminded_on = item["due_on"], item["basis"], item["title"], False, None
    for row in existing.values():
        if row.source != "rule:notice_reply":  # set by an action, not by facts
            db.delete(row)


def delete_case(db: Session, case: Case) -> None:
    from app.services import saath  # saath uses this module
    saath.leave(db, case.id)
    drop_blobs(db, [e.blob_id for e in case.evidence])
    db.delete(case)


def delete_user(db: Session, user: User) -> None:
    for case in db.query(Case).filter_by(user_id=user.id):
        delete_case(db, case)
    drop_blobs(db, [m.blob_id for m in db.query(MemoryItem).filter_by(user_id=user.id)])
    db.flush()
    db.delete(user)


def confirm_email(db: Session, user: User) -> None:
    """The person opened a link we sent to their address."""
    if db.get(ConfirmedEmail, user.id) is None:
        db.add(ConfirmedEmail(user_id=user.id))


def move_guest_data(db: Session, guest: User, member: User) -> None:
    """Keep work done before signing in."""
    for table in (Case, Deadline, MemoryItem, CourtSession, EmergencyContact, SosEvent, HelpRequest):
        db.query(table).filter(table.user_id == guest.id).update({"user_id": member.id}, synchronize_session=False)
    db.flush()
    db.expire_all()
    db.delete(guest)
