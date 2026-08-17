from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Column, DateTime, Float, String, Text, TypeDecorator
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class JSONEncodedDict(TypeDecorator):
    """Custom JSON type that handles datetime serialization."""
    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect) -> str | None:
        if value is None:
            return None
        return json.dumps(value, default=str)

    def process_result_value(self, value: str | None, dialect) -> Any:
        if value is None:
            return None
        return json.loads(value)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Case(Base):
    """Persistent case record for Execution Mode."""
    __tablename__ = "cases"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime, default=utc_now, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    # Pipeline outputs stored as JSON
    confirmed_case = Column(JSONEncodedDict, nullable=False)
    rights_analysis = Column(JSONEncodedDict, nullable=False)
    justice_route = Column(JSONEncodedDict, nullable=True)

    # Computed fields
    evidence_strength = Column(Float, default=0.0, nullable=False)
    current_action_needed = Column(Text, default="", nullable=False)
    resolution_readiness = Column(Float, default=0.0, nullable=False)
    status = Column(String(32), default="active", nullable=False)

    # Status history as JSON array of {timestamp, status, note}
    status_history = Column(JSONEncodedDict, default=list, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "confirmed_case": self.confirmed_case,
            "rights_analysis": self.rights_analysis,
            "justice_route": self.justice_route,
            "evidence_strength": self.evidence_strength,
            "current_action_needed": self.current_action_needed,
            "resolution_readiness": self.resolution_readiness,
            "status": self.status,
            "status_history": self.status_history,
        }