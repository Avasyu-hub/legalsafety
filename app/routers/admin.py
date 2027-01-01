"""Admin: verify advocates, handle Saath reports and see anonymous usage numbers. Admins cannot open cases or vaults."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.crypto import hash_password, verify_password
from app.db import SessionLocal, get_db
from app.deps import admin_user
from app.models import AdvocateProfile, Case, CourtSession, Evidence, LoginSession, SaathBlock, SaathConsent, SaathEntry, SaathReport, User
from app.routers.advocates import profile_view
from app.services import saath
from app.services.kb import CATEGORIES

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(admin_user)])


def ensure_admin() -> None:
    """Create or update the admin from ADMIN_EMAIL and ADMIN_PASSWORD."""
    settings = get_settings()
    email, password = settings.admin_email.strip().lower(), settings.admin_password
    if not email or not password:
        return
    if len(password) < 10:
        raise SystemExit("[JurisPath] ADMIN_PASSWORD must be at least 10 characters.")
    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).first()
        if user is None:
            user = User(email=email, name="Admin")
            db.add(user)
            db.flush()
        user.role = "admin"
        if not verify_password(password, user.password_hash):
            user.password_hash = hash_password(password)
            db.query(LoginSession).filter_by(user_id=user.id).delete()
        db.commit()


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0
    total, resolved = count(Case), count(Case, Case.status == "resolved")
    by_category = db.execute(select(Case.category, func.count()).group_by(Case.category)).all()
    return {"members": count(User, User.email.is_not(None)), "cases": total, "resolved": resolved, "resolution_rate": round(100 * resolved / total) if total else None,
            "routes_chosen": count(Case, Case.route_id.is_not(None)), "evidence_files": count(Evidence), "court_sessions": count(CourtSession), "saath_people": count(SaathEntry), "saath_agreed": count(SaathConsent),
            "pending_advocates": count(AdvocateProfile, AdvocateProfile.status == "pending"), "by_category": sorted(({"label": CATEGORIES[c].label, "count": n} for c, n in by_category if c in CATEGORIES), key=lambda r: -r["count"])}


@router.get("/advocates")
def applications(db: Session = Depends(get_db)):
    rows = db.query(AdvocateProfile, User.email).join(User, User.id == AdvocateProfile.user_id).order_by(AdvocateProfile.created_at.desc()).limit(500)
    return {"advocates": [{**profile_view(p, private=True), "email": email} for p, email in rows]}


class Review(BaseModel):
    status: Literal["verified", "rejected", "pending"]
    note: str = Field(default="", max_length=300)


@router.patch("/advocates/{user_id}")
def review(user_id: str, body: Review, db: Session = Depends(get_db)):
    profile = db.get(AdvocateProfile, user_id)
    if profile is None:
        raise HTTPException(404, "Not found.")
    profile.status, profile.review_note = body.status, body.note.strip()
    user = db.get(User, user_id)
    if user.role != "admin":
        user.role = "advocate" if body.status == "verified" else "citizen"
    db.commit()
    return applications(db)


@router.get("/reports")
def reports(db: Session = Depends(get_db)):
    """The reason written by the person who reported, and nothing from either case."""
    rows = db.query(SaathReport, User.email, User.created_at).join(User, User.id == SaathReport.user_id).order_by(SaathReport.created_at.desc()).limit(200).all()
    people = {r.user_id: {x.reporter_id for x, _, _ in rows if x.user_id == r.user_id} for r, _, _ in rows}
    return {"reports": [{"id": r.id, "email": email, "member_since": since.date().isoformat(), "reason": r.reason, "at": r.created_at.isoformat() + "Z", "reporters": len(people[r.user_id])} for r, email, since in rows]}


class Decision(BaseModel):
    action: Literal["remove", "dismiss"]


@router.post("/reports/{report_id}")
def decide(report_id: str, body: Decision, db: Session = Depends(get_db)):
    item = db.get(SaathReport, report_id)
    if item is None:
        raise HTTPException(404, "Not found.")
    if body.action == "remove":
        for case in db.query(Case).filter_by(user_id=item.user_id):
            saath.leave(db, case.id)
        if db.get(SaathBlock, item.user_id) is None:
            db.add(SaathBlock(user_id=item.user_id))
        db.query(SaathReport).filter_by(user_id=item.user_id).delete()
    else:
        db.delete(item)
    db.commit()
    return reports(db)
