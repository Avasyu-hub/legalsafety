"""Accounts. People can use the product as a guest and add an account later."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.crypto import hash_password, seal, unseal, verify_password
from app.db import get_db
from app.deps import client_ip, current_user, end_session, file_response, hit, limit, optional_user, signed_in_user, start_session
from app.models import AdvocateProfile, Case, CourtSession, Deadline, EmergencyContact, LoginSession, MemoryItem, SaathKey, SaathMessage, User
from app.services import mailer, saath, store

router = APIRouter(prefix="/api/auth", tags=["account"])


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class Register(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)
    name: str = Field(default="", max_length=120)


class Profile(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    email_reminders: bool | None = None


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(min_length=10, max_length=200)


def view(user: User | None) -> dict:
    if user is None:
        return {"signed_in": False, "guest": False}
    return {"signed_in": not user.is_guest, "guest": user.is_guest, "email": user.email, "name": user.name, "role": user.role, "email_reminders": user.email_reminders}


@router.get("/me")
def me(user: User | None = Depends(optional_user)):
    settings = get_settings()
    return {**view(user), "features": {"email": settings.email_enabled, "voice": bool(settings.sarvam_api_key), "ai": bool(settings.openrouter_api_key), "advocates": settings.advocate_directory_enabled}}


@router.post("/register", status_code=201, dependencies=[limit("register", 10, 3600)])
def register(body: Register, response: Response, db: Session = Depends(get_db), user: User | None = Depends(optional_user)):
    email = body.email.lower()
    if body.password.lower() in (email, email.split("@")[0]):
        raise HTTPException(422, "Choose a password that is not your email.")
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "An account with this email already exists. Please sign in.")
    fresh = user is None or not user.is_guest
    if fresh:
        user = User()
        db.add(user)
    user.email, user.password_hash, user.name = email, hash_password(body.password), body.name.strip()
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists. Please sign in.") from exc
    db.query(LoginSession).filter_by(user_id=user.id).delete()  # new session after a privilege change
    start_session(db, response, user)
    return view(user)


@router.post("/login", dependencies=[limit("login", 20, 900)])
def login(body: Credentials, request: Request, response: Response, db: Session = Depends(get_db), guest: User | None = Depends(optional_user)):
    email = body.email.lower()
    hit(f"login-account:{client_ip(request)}:{email}", 8, 900)
    user = db.query(User).filter_by(email=email).first()
    if not verify_password(body.password, user.password_hash if user else None):
        raise HTTPException(401, "That email and password do not match.")
    if guest and guest.is_guest:
        store.move_guest_data(db, guest, user)
    start_session(db, response, user)
    return view(user)


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    end_session(db, request, response)
    return {"ok": True}


@router.patch("/profile")
def profile(body: Profile, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(user, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    return view(user)


@router.post("/password", dependencies=[limit("password", 10, 3600)])
def change_password(body: PasswordChange, response: Response, user: User = Depends(signed_in_user), db: Session = Depends(get_db)):
    if not verify_password(body.current, user.password_hash):
        raise HTTPException(403, "Your current password is not right.")
    user.password_hash = hash_password(body.new)
    db.query(LoginSession).filter_by(user_id=user.id).delete()
    start_session(db, response, user)
    return {"ok": True}


def _fingerprint(user: User) -> str:
    return hashlib.sha256((user.password_hash or "").encode()).hexdigest()[:16]  # makes a reset link single-use


class Forgot(BaseModel):
    email: EmailStr


@router.post("/forgot", dependencies=[limit("forgot", 5, 3600)])
def forgot(body: Forgot, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    if not get_settings().email_enabled:
        raise HTTPException(503, "Password reset by email is not switched on for this site yet. Please contact support.")
    user = db.query(User).filter_by(email=body.email.lower()).first()
    if user:
        token = seal({"uid": user.id, "fp": _fingerprint(user)}, "reset", 3600)
        tasks.add_task(mailer.send, user.email, "Reset your JurisPath password",
                       f"Open this link within one hour to choose a new password:\n\n{get_settings().app_url.rstrip('/')}/login#reset={token}\n\nIf you did not ask for this, ignore this email.")
    return {"message": "If that email has an account, a reset link is on its way."}


class Reset(BaseModel):
    token: str = Field(max_length=2000)
    password: str = Field(min_length=10, max_length=200)


@router.post("/reset", dependencies=[limit("reset", 10, 3600)])
def reset(body: Reset, response: Response, db: Session = Depends(get_db)):
    data = unseal(body.token, "reset")
    user = db.get(User, data["uid"]) if data else None
    if user is None or data["fp"] != _fingerprint(user):
        raise HTTPException(400, "This reset link has expired or was already used. Please ask for a new one.")
    user.password_hash = hash_password(body.password)
    store.confirm_email(db, user)
    db.query(LoginSession).filter_by(user_id=user.id).delete()
    start_session(db, response, user)
    return view(user)


@router.post("/confirm/send", dependencies=[limit("confirm", 5, 3600)])
def send_confirmation(tasks: BackgroundTasks, user: User = Depends(signed_in_user)):
    if not get_settings().email_enabled:
        raise HTTPException(503, "Email is not switched on for this site yet.")
    token = seal({"uid": user.id, "email": user.email}, "confirm-email", 86400)
    tasks.add_task(mailer.send, user.email, "Confirm your email for JurisPath",
                   f"Open this link within one day to confirm your email:\n\n{get_settings().app_url.rstrip('/')}/account#confirm={token}\n\nIf you did not ask for this, ignore this email.")
    return {"message": f"We sent a link to {user.email}. Open it, then come back here."}


class Confirm(BaseModel):
    token: str = Field(max_length=2000)


@router.post("/confirm", dependencies=[limit("confirm-use", 20, 3600)])
def confirm(body: Confirm, db: Session = Depends(get_db)):
    data = unseal(body.token, "confirm-email")
    user = db.get(User, data["uid"]) if data else None
    if user is None or user.email != data["email"]:
        raise HTTPException(400, "This link has expired. Please ask for a new one.")
    store.confirm_email(db, user)
    db.commit()
    return {"ok": True}


@router.get("/export", dependencies=[limit("export", 6, 3600)])
def export(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything we hold about the person, in one zip."""
    def rows(items, *names):
        return [{n: getattr(i, n) for n in names} for i in items]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        out: dict = {"account": view(user), "cases": []}
        for case in db.query(Case).filter_by(user_id=user.id):
            out["cases"].append({"id": case.id, "category": case.category, "status": case.status, "outcome": case.outcome, "story": case.story, "facts": case.facts, "created_at": case.created_at,
                                 "steps": rows(case.steps, "title", "detail", "done_at"), "events": rows(case.events, "kind", "text", "created_at"),
                                 "evidence": rows(case.evidence, "filename", "kind", "note", "sha256", "created_at", "latitude", "longitude"), "documents": rows(case.documents, "title", "body", "updated_at")})
            if entry := saath.entry_for(db, case.id):
                out["cases"][-1]["saath"] = {"shown_to_people_i_agreed_to": entry.card, "details": [k.hint for k in db.query(SaathKey).filter_by(entry_id=entry.id) if k.hint],
                                             "my_messages": rows(db.query(SaathMessage).filter_by(entry_id=entry.id), "text", "created_at")}
            for i, e in enumerate(case.evidence, 1):
                zf.writestr(f"files/case-{case.id[:8]}/{i:02d}-{e.filename}", store.load_blob(db, e.blob_id))
        memory = db.query(MemoryItem).filter_by(user_id=user.id).all()
        for i, m in enumerate(memory, 1):
            if m.blob_id:
                zf.writestr(f"files/law-memory/{i:02d}-{m.filename}", store.load_blob(db, m.blob_id))
        out["law_memory"] = rows(memory, "title", "doc_type", "filename", "created_at")
        out["deadlines"] = rows(db.query(Deadline).filter_by(user_id=user.id), "title", "due_on", "basis", "done")
        out["emergency_contacts"] = rows(db.query(EmergencyContact).filter_by(user_id=user.id), "name", "phone", "email")
        out["court_practice"] = rows(db.query(CourtSession).filter_by(user_id=user.id), "category", "summary", "turns", "feedback", "created_at")
        if advocate := db.get(AdvocateProfile, user.id):
            out["advocate_profile"] = rows([advocate], "full_name", "enrolment_no", "bar_council", "state", "city", "areas", "languages", "status")[0]
        zf.writestr("jurispath-data.json", json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return file_response(buffer.getvalue(), "jurispath-my-data.zip", "application/zip")


class DeleteAccount(BaseModel):
    password: str = Field(default="", max_length=200)


@router.post("/delete", dependencies=[limit("delete", 10, 3600)])
def delete_account(body: DeleteAccount, request: Request, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not user.is_guest and not verify_password(body.password, user.password_hash):
        raise HTTPException(403, "That password is not right, so nothing was deleted.")
    store.delete_user(db, user)
    db.commit()
    end_session(db, request, response)
    return {"ok": True}
