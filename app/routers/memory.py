"""Law Memory: keep agreements, policies and warranties, and get told before their dates."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import DOCUMENT_TYPES, current_user, file_response, limit, optional_user, read_upload
from app.models import Case, Deadline, MemoryItem, User
from app.routers.cases import deadline_view
from app.services import deadlines, extract, store
from app.services.kb import parse_iso

router = APIRouter(prefix="/api", tags=["memory"])
DOC_TYPES = ("agreement", "policy", "warranty", "notice", "court", "id", "other")


def _view(db: Session, user: User | None) -> dict:
    if user is None:
        return {"items": [], "dates": []}
    items = db.query(MemoryItem).filter_by(user_id=user.id).order_by(MemoryItem.created_at.desc()).all()
    dates = db.query(Deadline).filter_by(user_id=user.id).order_by(Deadline.done, Deadline.due_on).all()
    labels = {c.id: (c.facts.get("summary") or "")[:80] for c in db.query(Case).filter_by(user_id=user.id)}
    return {"items": [{"id": m.id, "title": m.title, "doc_type": m.doc_type, "filename": m.filename, "size": m.size, "created_at": m.created_at.isoformat() + "Z",
                       "dates": [deadline_view(d) for d in dates if d.memory_id == m.id]} for m in items],
            "dates": [{**deadline_view(d), "case_label": labels.get(d.case_id, "")} for d in dates]}


@router.get("/memory")
def list_memory(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    return _view(db, user)


@router.post("/memory", status_code=201, dependencies=[limit("memory", 40, 3600)])
def add(file: UploadFile = File(...), title: str = Form("", max_length=160), doc_type: str = Form("other"), allow_ai: bool = Form(False), user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Saves the file and returns suggested dates. Nothing is tracked until the person confirms a date."""
    name, mime, data = read_upload(file, DOCUMENT_TYPES | {".docx"})
    if db.query(MemoryItem).filter_by(user_id=user.id).count() >= 100:
        raise HTTPException(409, "You can keep up to 100 documents.")
    store.check_quota(db, user.id, len(data))
    text, _ = extract.extract_text(mime, data, allow_ai=allow_ai)
    item = MemoryItem(user_id=user.id, blob_id=store.save_blob(db, data), title=title.strip() or name.rsplit(".", 1)[0], doc_type=doc_type if doc_type in DOC_TYPES else "other", filename=name, mime=mime, size=len(data))
    db.add(item)
    db.commit()
    return {"id": item.id, "suggested": deadlines.for_document(text), "read": bool(text.strip()), **_view(db, user)}


def _item(db: Session, user: User | None, item_id: str) -> MemoryItem:
    item = db.get(MemoryItem, item_id)
    if user is None or item is None or item.user_id != user.id:
        raise HTTPException(404, "Document not found.")
    return item


@router.get("/memory/{item_id}/file")
def download(item_id: str, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    item = _item(db, user, item_id)
    return file_response(store.load_blob(db, item.blob_id), item.filename, item.mime, inline=True)


@router.delete("/memory/{item_id}")
def remove(item_id: str, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    item = _item(db, user, item_id)
    store.drop_blobs(db, [item.blob_id])
    db.delete(item)
    db.commit()
    return _view(db, user)


class NewDate(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    due_on: date
    basis: str = Field(default="", max_length=300)
    memory_id: str | None = Field(default=None, max_length=32)
    lead_days: int = Field(default=7, ge=0, le=120)


@router.post("/dates", status_code=201)
def add_date(body: NewDate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.memory_id:
        _item(db, user, body.memory_id)
    if db.query(Deadline).filter_by(user_id=user.id).count() >= 500:
        raise HTTPException(409, "You have too many dates. Please delete some.")
    db.add(Deadline(user_id=user.id, source="document" if body.memory_id else "manual", **body.model_dump()))
    db.commit()
    return _view(db, user)


class DateUpdate(BaseModel):
    done: bool | None = None
    title: str | None = Field(default=None, min_length=2, max_length=160)
    due_on: str | None = Field(default=None, max_length=10)


def _date(db: Session, user: User | None, date_id: str) -> Deadline:
    row = db.get(Deadline, date_id)
    if user is None or row is None or row.user_id != user.id:
        raise HTTPException(404, "Date not found.")
    return row


@router.patch("/dates/{date_id}")
def update_date(date_id: str, body: DateUpdate, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    row = _date(db, user, date_id)
    if body.done is not None:
        row.done = body.done
    if body.title:
        row.title = body.title.strip()
    if body.due_on:
        if not (day := parse_iso(body.due_on)):
            raise HTTPException(422, "Please enter a valid date.")
        row.due_on, row.reminded_on = day, None
        if row.source.startswith("rule:") and row.source != "rule:notice_reply":
            row.source = "manual"  # the person took control of this date
    db.commit()
    return _view(db, user)


@router.delete("/dates/{date_id}")
def delete_date(date_id: str, user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    db.delete(_date(db, user, date_id))
    db.commit()
    return _view(db, user)


@router.get("/dates/calendar.ics")
def calendar(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    rows = db.query(Deadline).filter_by(user_id=user.id, done=False).order_by(Deadline.due_on).all() if user else []
    return file_response(deadlines.ics(rows).encode(), "jurispath-dates.ics", "text/calendar")
