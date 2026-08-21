"""Pydantic models for the Justice Router module."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.legal_dna import ConfirmedLegalDNAResponse
from app.models.rights_radar import RightsRadarResponse


class JusticeRouterRequest(BaseModel):
    """Input to Justice Router: confirmed case + rights analysis + optional user answers."""

    confirmedCase: ConfirmedLegalDNAResponse = Field(
        description="The user-confirmed Legal DNA record (confirmed=True)."
    )
    rightsAnalysis: RightsRadarResponse = Field(
        description="The Rights Radar output for the same case."
    )
    userInputs: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Answers to needsInput questions from a previous call. "
            "Supply this on a second pass to get full procedure steps."
        ),
    )


class ScoredRoute(BaseModel):
    """A legal forum/authority with scores across five dimensions."""

    forumName: str = Field(description="Name of the legal forum or authority.")
    description: str = Field(
        description="Brief description of this forum and when it applies."
    )
    costScore: int = Field(ge=1, le=5, description="1=very expensive, 5=free or minimal cost.")
    timeScore: int = Field(ge=1, le=5, description="1=years, 5=days to weeks.")
    riskScore: int = Field(ge=1, le=5, description="1=high risk of adverse outcome, 5=very low risk.")
    effortScore: int = Field(ge=1, le=5, description="1=heavy advocate+paperwork burden, 5=minimal effort.")
    evidenceScore: int = Field(ge=1, le=5, description="1=insufficient evidence, 5=very strong evidence.")
    overallScore: int = Field(ge=0, le=100, description="Weighted composite score scaled to 0-100.")


class ProcedureStep(BaseModel):
    """One step in the recommended filing/action procedure."""

    stepNumber: int
    action: str = Field(description="Concrete action the user must take.")
    expectedDuration: str | None = Field(
        default=None,
        description="Approximate time this step takes or how long to wait.",
    )


class JusticeRouterResponse(BaseModel):
    """Structured output of the Justice Router evaluation."""

    routes: list[ScoredRoute] = Field(
        description="All identified forums, ranked by overallScore descending."
    )
    recommendedRoute: str = Field(
        description="forumName of the highest-scoring route."
    )
    procedureSteps: list[ProcedureStep] = Field(
        default_factory=list,
        description=(
            "Exact steps for the recommended route. Empty on first pass "
            "when needsInput is non-empty."
        ),
    )
    needsInput: list[str] | None = Field(
        default=None,
        description=(
            "Questions to ask the user before scoring can be finalised. "
            "If non-empty, call this endpoint again with userInputs answered."
        ),
    )
