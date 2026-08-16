"""Pydantic models for Case Execution Mode & Compiler."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, ConfigDict


class CaseStatus(str):
    ACTIVE = "active"
    AWAITING_RESPONSE = "awaiting_response"
    RESOLVED = "resolved"


class StatusHistoryEntry(BaseModel):
    """A single entry in the case's status history."""
    timestamp: datetime
    status: str
    note: str | None = None


class CaseBase(BaseModel):
    """Core case data stored in the database."""
    id: uuid.UUID
    createdAt: datetime
    updatedAt: datetime
    confirmedCase: dict[str, Any]
    rightsAnalysis: dict[str, Any]
    justiceRoute: dict[str, Any] | None
    evidenceStrength: float = Field(ge=0, le=100, default=0)
    currentActionNeeded: str = ""
    resolutionReadiness: float = Field(ge=0, le=100, default=0)
    status: str = CaseStatus.ACTIVE
    statusHistory: list[StatusHistoryEntry] = Field(default_factory=list)


class CaseCreate(BaseModel):
    """Input for creating a case via /execute (full pipeline output)."""
    confirmedCase: dict[str, Any]
    rightsAnalysis: dict[str, Any]
    justiceRoute: dict[str, Any] | None = None


class CaseCompileRequest(BaseModel):
    """Input for manual case compilation via /compile."""
    disputeType: str = Field(min_length=1)
    summary: str = Field(min_length=10)
    rightsIdentified: list[str] | None = None
    routeChosen: str | None = None
    evidence: list[str] | None = None


class CaseUpdateRequest(BaseModel):
    """Input for updating a case's progress."""
    note: str = Field(min_length=1)
    newStatus: str | None = None
    evidenceAdded: list[str] | None = None


class CaseDashboardResponse(BaseModel):
    """Full dashboard response for a case."""
    id: uuid.UUID
    createdAt: datetime
    updatedAt: datetime
    disputeType: str
    claimant: str
    respondent: str
    amount: float | None
    rightsSummary: dict[str, int]
    recommendedRoute: str | None
    evidenceStrength: float
    resolutionReadiness: float
    currentActionNeeded: str
    status: str
    statusHistory: list[StatusHistoryEntry]
    procedureStepsTotal: int
    procedureStepsCompleted: int


class CaseExecuteResponse(BaseModel):
    """Response from /execute endpoint."""
    caseId: uuid.UUID
    message: str
    dashboard: CaseDashboardResponse


class CaseCompileResponse(BaseModel):
    """Response from /compile endpoint."""
    caseId: uuid.UUID
    message: str
    dashboard: CaseDashboardResponse


class CaseUpdateResponse(BaseModel):
    """Response from /update endpoint."""
    caseId: uuid.UUID
    message: str
    dashboard: CaseDashboardResponse