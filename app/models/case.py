"""Models for the automatic confirmation-to-rights-to-justice workflow."""

from pydantic import BaseModel, Field

from app.models.legal_dna import ConfirmedLegalDNAResponse
from app.models.rights_radar import RightsRadarResponse
from app.models.justice_router import JusticeRouterResponse


class CaseProceedResponse(BaseModel):
    """The confirmed case, its Rights Radar analysis, and Justice Router result."""

    confirmedCase: ConfirmedLegalDNAResponse
    rightsAnalysis: RightsRadarResponse
    justiceRoute: JusticeRouterResponse | None = Field(
        default=None,
        description=(
            "Justice Router result. Null only if Rights Radar itself fails. "
            "When needsAdditionalInput is non-empty, this contains a partial result "
            "(routes + recommendedRoute, but procedureSteps is empty)."
        ),
    )
    needsAdditionalInput: list[str] | None = Field(
        default=None,
        description=(
            "Questions the Justice Router needs answered before it can generate "
            "procedure steps. If non-empty, surface these to the user and call "
            "/api/case/proceed again with userInputs in the payload."
        ),
    )
