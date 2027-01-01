"""Database tables."""
from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, EncryptedJSON, EncryptedText


def new_id() -> str:
    return uuid.uuid4().hex


def now() -> datetime:
    """Naive UTC, so SQLite and Postgres behave the same."""
    return datetime.now(UTC).replace(tzinfo=None)


def pk() -> Mapped[str]:
    return mapped_column(String(32), primary_key=True, default=new_id)


def owner(target: str, nullable: bool = False) -> Mapped[str]:
    return mapped_column(
        String(32), ForeignKey(target, ondelete="CASCADE"), index=True, nullable=nullable
    )


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    email: Mapped[str | None] = mapped_column(String(254), unique=True, nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(200), nullable=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str] = mapped_column(String(16), default="citizen")  # citizen | advocate | admin
    email_reminders: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=now)

    @property
    def is_guest(self) -> bool:
        return self.email is None


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = owner("users.id")
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class Blob(Base):
    """Encrypted file contents. Kept in the database so redeploys never lose evidence."""
    __tablename__ = "blobs"
    id: Mapped[str] = pk()
    data: Mapped[bytes] = mapped_column(LargeBinary)


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")
    category: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | waiting | resolved
    outcome: Mapped[str] = mapped_column(String(300), default="")
    story: Mapped[str] = mapped_column(EncryptedText)
    facts: Mapped[dict] = mapped_column(EncryptedJSON)
    language: Mapped[str] = mapped_column(String(10), default="en")
    route_id: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)

    steps: Mapped[list[Step]] = relationship(
        cascade="all, delete-orphan", order_by="Step.position", passive_deletes=True)
    events: Mapped[list[Event]] = relationship(
        cascade="all, delete-orphan", order_by="Event.created_at", passive_deletes=True)
    evidence: Mapped[list[Evidence]] = relationship(
        cascade="all, delete-orphan", order_by="Evidence.created_at", passive_deletes=True)
    documents: Mapped[list[Document]] = relationship(
        cascade="all, delete-orphan", order_by="Document.created_at", passive_deletes=True)


class Step(Base):
    __tablename__ = "steps"
    id: Mapped[str] = pk()
    case_id: Mapped[str] = owner("cases.id")
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    detail: Mapped[str] = mapped_column(Text, default="")
    duration: Mapped[str] = mapped_column(String(60), default="")
    link: Mapped[str] = mapped_column(String(300), default="")
    action: Mapped[str] = mapped_column(String(40), default="")  # e.g. "document:legal_notice"
    done_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Event(Base):
    __tablename__ = "events"
    id: Mapped[str] = pk()
    case_id: Mapped[str] = owner("cases.id")
    kind: Mapped[str] = mapped_column(String(20))  # note | system | evidence | step | status
    text: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Evidence(Base):
    __tablename__ = "evidence"
    id: Mapped[str] = pk()
    case_id: Mapped[str] = owner("cases.id")
    blob_id: Mapped[str] = mapped_column(String(32))
    filename: Mapped[str] = mapped_column(EncryptedText)
    mime: Mapped[str] = mapped_column(String(100))
    size: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(40), default="other")
    note: Mapped[str] = mapped_column(EncryptedText, default="")
    text: Mapped[str] = mapped_column(EncryptedText, default="")
    findings: Mapped[dict] = mapped_column(EncryptedJSON, default=dict)
    sha256: Mapped[str] = mapped_column(String(64))
    device_sha256: Mapped[str] = mapped_column(String(64), default="")
    captured_at: Mapped[str] = mapped_column(String(40), default="")
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    added_by: Mapped[str] = mapped_column(String(80), default="you")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Document(Base):
    """A drafted document: legal notice, complaint, FIR draft and so on."""
    __tablename__ = "documents"
    id: Mapped[str] = pk()
    case_id: Mapped[str] = owner("cases.id")
    kind: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)


class MemoryItem(Base):
    """Law Memory: agreements, policies and warranties kept with their key dates."""
    __tablename__ = "memory_items"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")
    blob_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    title: Mapped[str] = mapped_column(EncryptedText)
    doc_type: Mapped[str] = mapped_column(String(30), default="other")
    filename: Mapped[str] = mapped_column(EncryptedText, default="")
    mime: Mapped[str] = mapped_column(String(100), default="")
    size: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class Deadline(Base):
    __tablename__ = "deadlines"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")
    case_id: Mapped[str | None] = owner("cases.id", nullable=True)
    memory_id: Mapped[str | None] = owner("memory_items.id", nullable=True)
    title: Mapped[str] = mapped_column(EncryptedText)
    due_on: Mapped[date] = mapped_column(Date, index=True)
    basis: Mapped[str] = mapped_column(EncryptedText, default="")
    source: Mapped[str] = mapped_column(String(40), default="manual")  # manual | document | rule:<id>
    lead_days: Mapped[int] = mapped_column(Integer, default=7)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    reminded_on: Mapped[date | None] = mapped_column(Date, nullable=True)


class CaseShare(Base):
    """Trusted Person access, by unguessable link."""
    __tablename__ = "case_shares"
    id: Mapped[str] = pk()
    case_id: Mapped[str] = owner("cases.id")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    label: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(10), default="view")  # view | help
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class AdvocateProfile(Base):
    __tablename__ = "advocate_profiles"
    user_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    enrolment_no: Mapped[str] = mapped_column(String(60))
    bar_council: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(50), index=True)
    city: Mapped[str] = mapped_column(String(80))
    areas: Mapped[str] = mapped_column(String(300), default="")  # comma-separated category keys
    languages: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending | verified | rejected
    review_note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class HelpRequest(Base):
    __tablename__ = "help_requests"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")
    advocate_id: Mapped[str] = owner("users.id")
    case_id: Mapped[str | None] = owner("cases.id", nullable=True)
    message: Mapped[str] = mapped_column(EncryptedText)
    contact: Mapped[str] = mapped_column(EncryptedText)
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending|accepted|declined|closed
    reply: Mapped[str] = mapped_column(EncryptedText, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# --- Saath: people with a problem with the same person or company --------------------------------

class SaathGroup(Base):
    __tablename__ = "saath_groups"
    id: Mapped[str] = pk()
    last_number: Mapped[int] = mapped_column(Integer, default=0)  # "Person 3" is never given to someone else
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SaathEntry(Base):
    """One case taking part. `card` holds what its owner chose to show people they agree to."""
    __tablename__ = "saath_entries"
    id: Mapped[str] = pk()
    case_id: Mapped[str] = mapped_column(String(32), ForeignKey("cases.id", ondelete="CASCADE"), unique=True)
    group_id: Mapped[str] = owner("saath_groups.id")
    number: Mapped[int] = mapped_column(Integer)
    card: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    read_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SaathKey(Base):
    """Only a keyed fingerprint of the phone, UPI ID or GST number is kept, plus a masked hint for its owner."""
    __tablename__ = "saath_keys"
    id: Mapped[str] = pk()
    entry_id: Mapped[str] = owner("saath_entries.id")
    kind: Mapped[str] = mapped_column(String(10))  # phone | upi | gst
    code: Mapped[str] = mapped_column(String(64), index=True)
    hint: Mapped[str] = mapped_column(EncryptedText, default="")  # empty when worked out from another detail


class SaathConsent(Base):
    """`from_id` agrees that `to_id` may see their card. It opens only when both have agreed."""
    __tablename__ = "saath_consents"
    __table_args__ = (UniqueConstraint("from_id", "to_id"),)
    id: Mapped[str] = pk()
    from_id: Mapped[str] = owner("saath_entries.id")
    to_id: Mapped[str] = owner("saath_entries.id")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SaathMessage(Base):
    __tablename__ = "saath_messages"
    id: Mapped[str] = pk()
    group_id: Mapped[str] = owner("saath_groups.id")
    entry_id: Mapped[str] = owner("saath_entries.id")
    text: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SaathReport(Base):
    __tablename__ = "saath_reports"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")  # the person reported
    reporter_id: Mapped[str] = owner("users.id")
    reason: Mapped[str] = mapped_column(EncryptedText)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SaathBlock(Base):
    __tablename__ = "saath_blocks"
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class ConfirmedEmail(Base):
    __tablename__ = "confirmed_emails"
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class CourtSession(Base):
    __tablename__ = "court_sessions"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")
    category: Mapped[str] = mapped_column(String(32))
    difficulty: Mapped[str] = mapped_column(String(12))
    language: Mapped[str] = mapped_column(String(10))
    summary: Mapped[str] = mapped_column(EncryptedText)
    turns: Mapped[list] = mapped_column(EncryptedJSON)
    feedback: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")
    name: Mapped[str] = mapped_column(EncryptedText)
    phone: Mapped[str] = mapped_column(EncryptedText)
    email: Mapped[str] = mapped_column(EncryptedText, default="")


class SosEvent(Base):
    __tablename__ = "sos_events"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = owner("users.id")
    location: Mapped[dict | None] = mapped_column(EncryptedJSON, nullable=True)
    delivery: Mapped[dict] = mapped_column(EncryptedJSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


# --- Survivor vault. Deliberately has no link of any kind to the users table. --------------------

class SafeVault(Base):
    __tablename__ = "safe_vaults"
    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    salt: Mapped[bytes] = mapped_column(LargeBinary)
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SafeItem(Base):
    """`meta` and `data` are encrypted with the vault's own key, not the server key."""
    __tablename__ = "safe_items"
    id: Mapped[str] = pk()
    vault_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("safe_vaults.code_hash", ondelete="CASCADE"), index=True)
    meta: Mapped[bytes] = mapped_column(LargeBinary)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)


class SafeGrant(Base):
    """Read-only access the vault owner gives to an advocate, NGO or trusted person."""
    __tablename__ = "safe_grants"
    id: Mapped[str] = pk()
    vault_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("safe_vaults.code_hash", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    salt: Mapped[bytes] = mapped_column(LargeBinary)
    wrapped_key: Mapped[bytes] = mapped_column(LargeBinary)
    label: Mapped[bytes] = mapped_column(LargeBinary)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class SafeRequest(Base):
    """A document the helper has asked the vault owner for."""
    __tablename__ = "safe_requests"
    id: Mapped[str] = pk()
    vault_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("safe_vaults.code_hash", ondelete="CASCADE"), index=True)
    grant_id: Mapped[str] = mapped_column(String(32))
    text: Mapped[bytes] = mapped_column(LargeBinary)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
