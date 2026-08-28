import json
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import (
    EmergencyContact,
    SosEvent,
    EmergencyContactCreate,
    EmergencyContactResponse,
    SosTriggerRequest,
    SosTriggerResponse,
)
from app.services.email import send_sos_alert_email

router = APIRouter(prefix="/sos", tags=["sos"])
MAX_CONTACTS_PER_USER = 3


@router.post("/contacts", response_model=EmergencyContactResponse)
async def create_contact(
    request: EmergencyContactCreate,
    db: Session = Depends(get_db),
):
    existing_count = db.query(EmergencyContact).filter(
        EmergencyContact.user_id == request.userId
    ).count()
    if existing_count >= MAX_CONTACTS_PER_USER:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum of {MAX_CONTACTS_PER_USER} emergency contacts per user reached",
        )

    contact_id = uuid.uuid4().hex
    contact = EmergencyContact(
        id=contact_id,
        user_id=request.userId,
        name=request.name,
        phone=request.phone,
        email=request.email,
        created_at=datetime.utcnow(),
    )
    db.add(contact)
    db.commit()

    return EmergencyContactResponse(
        id=contact.id,
        userId=contact.user_id,
        name=contact.name,
        phone=contact.phone,
        email=contact.email,
        createdAt=contact.created_at.isoformat(),
    )


@router.get("/contacts/{user_id}", response_model=list[EmergencyContactResponse])
async def get_contacts(
    user_id: str,
    db: Session = Depends(get_db),
):
    contacts = db.query(EmergencyContact).filter(
        EmergencyContact.user_id == user_id
    ).all()

    return [
        EmergencyContactResponse(
            id=c.id,
            userId=c.user_id,
            name=c.name,
            phone=c.phone,
            email=c.email,
            createdAt=c.created_at.isoformat(),
        )
        for c in contacts
    ]


@router.delete("/contacts/{contact_id}")
async def delete_contact(
    contact_id: str,
    db: Session = Depends(get_db),
):
    contact = db.query(EmergencyContact).filter(EmergencyContact.id == contact_id).first()
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")

    db.delete(contact)
    db.commit()
    return {"message": "Contact deleted"}


@router.post("/trigger", response_model=SosTriggerResponse)
async def trigger_sos(
    request: SosTriggerRequest,
    db: Session = Depends(get_db),
):
    contacts = db.query(EmergencyContact).filter(
        EmergencyContact.user_id == request.userId
    ).all()

    if not contacts:
        raise HTTPException(status_code=400, detail="No emergency contacts found for user")

    event_id = uuid.uuid4().hex

    delivery_status = {}
    for contact in contacts:
        delivery_status[contact.id] = {"email": "pending", "sms": "pending"}

    sos_event = SosEvent(
        id=event_id,
        user_id=request.userId,
        latitude=request.latitude,
        longitude=request.longitude,
        triggered_at=datetime.utcnow(),
        delivery_status=json.dumps(delivery_status),
    )
    db.add(sos_event)
    db.commit()

    maps_url = f"https://www.google.com/maps?q={request.latitude},{request.longitude}"
    user_name = f"User {request.userId[:8]}"

    for contact in contacts:
        email_sent = send_sos_alert_email(
            to_email=contact.email,
            contact_name=contact.name,
            user_name=user_name,
            latitude=request.latitude,
            longitude=request.longitude,
            maps_url=maps_url,
        )
        delivery_status[contact.id]["email"] = "sent" if email_sent else "failed"

    sos_event.delivery_status = json.dumps(delivery_status)
    db.commit()

    return SosTriggerResponse(
        eventId=event_id,
        contacts=[
            EmergencyContactResponse(
                id=c.id,
                userId=c.user_id,
                name=c.name,
                phone=c.phone,
                email=c.email,
                createdAt=c.created_at.isoformat(),
            )
            for c in contacts
        ],
        deliveryStatus=delivery_status,
    )