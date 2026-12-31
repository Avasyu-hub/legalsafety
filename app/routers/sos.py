"""Emergency contacts and SOS alerts."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import current_user, hit, limit, optional_user
from app.models import EmergencyContact, SosEvent, User, now
from app.services import mailer

router = APIRouter(prefix="/api/sos", tags=["sos"])


def _contacts(db: Session, user: User | None) -> list[EmergencyContact]:
    return db.query(EmergencyContact).filter_by(user_id=user.id).all() if user else []


@router.get("/contacts")
def contacts(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    return {"contacts": [{"id": c.id, "name": c.name, "phone": c.phone, "email": c.email} for c in _contacts(db, user)], "email_ready": get_settings().email_enabled}


class NewContact(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    phone: str = Field(pattern=r"^\+?[0-9 \-]{8,16}$")
    email: EmailStr | None = None


@router.post("/contacts", status_code=201)
def add_contact(body: NewContact, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if len(_contacts(db, user)) >= 5:
        raise HTTPException(409, "You can save up to 5 contacts.")
    digits = "".join(c for c in body.phone if c.isdigit())
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    phone = f"+91{digits}" if len(digits) == 10 else f"+{digits}"
    db.add(EmergencyContact(user_id=user.id, name=body.name.strip(), phone=phone, email=(body.email or "").lower()))
    db.commit()
    return contacts(user, db)


@router.delete("/contacts/{contact_id}")
def remove_contact(contact_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(EmergencyContact).filter_by(id=contact_id, user_id=user.id).delete()
    db.commit()
    return contacts(user, db)


class Trigger(BaseModel):
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0)


@router.post("/trigger", dependencies=[limit("sos", 20, 3600)])
def trigger(body: Trigger, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Emails contacts if email is set up, and reports exactly what was and was not sent."""
    hit(f"sos-user:{user.id}", 6, 600)
    people = _contacts(db, user)
    where = f"https://maps.google.com/?q={body.latitude:.6f},{body.longitude:.6f}" if body.latitude is not None and body.longitude is not None else ""
    name = user.name or "Someone who trusts you"
    message = f"EMERGENCY: {name} needs help and asked us to alert you. " + (f"Location: {where} " if where else "Location was not available. ") + "Please call them now. If you cannot reach them, call 112."
    settings = get_settings()

    def deliver(contact: tuple[str, str, str]) -> dict:
        contact_name, phone, email = contact
        state = "no_email" if not email else "off" if not settings.email_enabled else "sent" if mailer.send(email, f"EMERGENCY alert from {name}", message) else "failed"
        return {"name": contact_name, "phone": phone, "email": state}
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(deliver, [(c.name, c.phone, c.email) for c in people]))
    db.query(SosEvent).filter(SosEvent.user_id == user.id, SosEvent.created_at < now() - timedelta(days=30)).delete()
    db.add(SosEvent(user_id=user.id, location=body.model_dump() if where else None, delivery={"results": results}))
    db.commit()
    return {"message": message, "results": results, "sent": sum(r["email"] == "sent" for r in results)}
