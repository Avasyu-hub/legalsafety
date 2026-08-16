"""Models for the automatic confirmation-to-rights workflow."""

from pydantic import BaseModel

from app.models.legal_dna import ConfirmedLegalDNAResponse
from app.models.rights_radar import RightsRadarResponse


class CaseProceedResponse(BaseModel):
    """The confirmed case and its Rights Radar analysis from one user action."""

    confirmedCase: ConfirmedLegalDNAResponse
    rightsAnalysis: RightsRadarResponse
