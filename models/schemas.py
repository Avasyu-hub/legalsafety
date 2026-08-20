from pydantic import BaseModel, Field
from typing import Optional, Literal
from enum import Enum


class DisputeType(str, Enum):
    MONEY_RECOVERY = "money_recovery"
    CHEQUE_BOUNCE = "cheque_bounce"
    RENT_DISPUTE = "rent_dispute"
    SALARY_DUES = "salary_dues"
    SIMPLE_CONTRACT = "simple_contract"
    CONSUMER_COMPLAINT = "consumer_complaint"
    DEFECTIVE_PRODUCT = "defective_product"
    SERVICE_DEFICIENCY = "service_deficiency"
    UNFAIR_TRADE_PRACTICE = "unfair_trade_practice"
    PRODUCT_LIABILITY = "product_liability"
    PROPERTY_DISPUTE = "property_dispute"
    CONTRACT_BREACH = "contract_breach"
    PARTITION = "partition"
    INJUNCTION = "injunction"
    SPECIFIC_PERFORMANCE = "specific_performance"
    DECLARATION = "declaration"
    WRIT_MANDAMUS = "writ_mandamus"
    WRIT_CERTIORARI = "writ_certiorari"
    WRIT_PROHIBITION = "writ_prohibition"
    FUNDAMENTAL_RIGHTS = "fundamental_rights"
    ADMINISTRATIVE_ACTION = "administrative_action"
    STATUTORY_DUTY = "statutory_duty"


class Urgency(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class CaseComplexity(str, Enum):
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"


class CostSource(str, Enum):
    ESTIMATED = "estimated"
    DOCUMENT = "document"


class SuccessLikelihood(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ROIAnalyzeRequest(BaseModel):
    claimValue: float = Field(..., gt=0, description="Claim value in INR")
    disputeType: DisputeType = Field(..., description="Type of legal dispute")
    caseDescription: str = Field(..., min_length=10, max_length=5000, description="Brief description of the case")
    hasStrongEvidence: bool = Field(..., description="Whether you have strong documentary evidence")
    urgency: Urgency = Field(..., description="Urgency of resolution")
    state: str = Field(..., min_length=1, max_length=50, description="Indian state where case would be filed")
    caseComplexity: CaseComplexity = Field(..., description="Complexity of the case")


class ROIAnalyzeWithDocumentRequest(BaseModel):
    claimValue: float = Field(..., gt=0)
    disputeType: DisputeType
    caseDescription: str = Field(..., min_length=10, max_length=5000)
    hasStrongEvidence: bool
    urgency: Urgency
    state: str = Field(..., min_length=1, max_length=50)
    caseComplexity: CaseComplexity


class RouteAnalysis(BaseModel):
    routeName: str
    estimatedCost: str
    costSource: CostSource
    estimatedTimeMonths: str
    successLikelihood: SuccessLikelihood
    netBenefit: str
    description: str
    officialFeeCheckUrl: Optional[str] = None


class ROIAnalyzeResponse(BaseModel):
    routes: list[RouteAnalysis]
    recommendation: str
    recommendationReasoning: str
    disclaimer: str


class DocumentExtractionResult(BaseModel):
    extracted_fees: dict[str, float]
    raw_text: str
    confidence: float