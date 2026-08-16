"""Pydantic models for the Rights Radar module."""

from typing import Literal

from pydantic import BaseModel, Field

from app.models.legal_dna import ConfirmedLegalDNAResponse

RightCategory = Literal["green", "yellow", "red"]


class RightsRadarRequest(ConfirmedLegalDNAResponse):
    """The confirmed Legal DNA record passed into Rights Radar.

    Inherits the full ConfirmedLegalDNAResponse shape; no extra fields are
    needed.  Kept as a named model so the OpenAPI schema is self-documenting
    and the router import graph stays tidy.
    """


class EvaluatedRight(BaseModel):
    """A single potential right or legal protection assessed against the case."""

    name: str = Field(description="Short name of the right or protection.")
    category: RightCategory = Field(
        description=(
            "green = clearly applicable based on the facts; "
            "yellow = conditional, depends on missing or unclear information; "
            "red = a limitation, bar, or reason it may not apply."
        )
    )
    explanation: str = Field(
        description=(
            "Plain-English explanation of why this right does or does not apply.  "
            "Always ends with the standard disclaimer that this is pattern-based "
            "analysis, not certified legal advice."
        )
    )
    relevantLaw: str | None = Field(
        default=None,
        description="Indian statute, section, or rule most relevant to this right.",
    )


class RightsRadarResponse(BaseModel):
    """Structured output of the Rights Radar evaluation."""

    rights: list[EvaluatedRight] = Field(
        description="All rights and protections assessed for this case."
    )
    uncertaintyFlags: list[str] = Field(
        default_factory=list,
        description=(
            "Warnings about low-confidence fields that could affect the evaluation.  "
            "Each flag is actionable: e.g. 'Respondent identity has low confidence -- "
            "verify before filing.'"
        ),
    )
