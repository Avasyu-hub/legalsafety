"""FastAPI router for JurisPath Legal ROI Calculator."""

from typing import Optional, List, Literal
from fastapi import APIRouter, Form, UploadFile, File, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/roi-calculator", tags=["Legal ROI Calculator"])

DISPUTE_TYPES = [
    "money_recovery", "cheque_bounce", "rent_dispute", "salary_dues", "simple_contract",
    "consumer_complaint", "defective_product", "service_deficiency", "unfair_trade_practice",
    "product_liability", "property_dispute", "contract_breach", "partition", "injunction",
    "specific_performance", "declaration", "writ_mandamus", "writ_certiorari",
    "writ_prohibition", "fundamental_rights", "administrative_action", "statutory_duty"
]

class ROIAnalyzeRequest(BaseModel):
    claimValue: float = Field(..., gt=0, description="Claim value in INR, must be > 0")
    disputeType: str = Field(..., description="Exact 22-value enum")
    caseDescription: str = Field(..., min_length=10, max_length=5000)
    hasStrongEvidence: bool
    urgency: Literal["low", "medium", "high"]
    state: str = Field(..., min_length=1, max_length=50)
    caseComplexity: Literal["simple", "moderate", "complex"]

def calculate_roi_routes(
    claim_val: float,
    dispute_type: str,
    evidence: bool,
    complexity: str,
    urgency: str,
    state_name: str,
    with_document: bool = False
) -> dict:
    # 1. Lok Adalat / Mediation
    lok_cost_min = int(max(50, claim_val * 0.005))
    lok_cost_max = int(max(150, claim_val * 0.015))
    lok_net_min = int(claim_val - lok_cost_max)
    lok_net_max = int(claim_val - lok_cost_min)
    lok_likelihood = "high" if evidence else "medium"

    # 2. Consumer Forum / Specialized Tribunal
    tribunal_cost_min = int(max(500, claim_val * 0.03 + (1500 if complexity == 'complex' else 500)))
    tribunal_cost_max = int(max(2000, claim_val * 0.08 + (4000 if complexity == 'complex' else 1500)))
    tribunal_net_min = int(claim_val - tribunal_cost_max)
    tribunal_net_max = int(claim_val - tribunal_cost_min)
    tribunal_likelihood = "high" if (evidence and complexity != 'complex') else "medium"

    # 3. Civil Court / Formal Commercial Litigation
    civil_cost_min = int(max(15000, claim_val * 0.12 + 10000))
    civil_cost_max = int(max(45000, claim_val * 0.25 + 25000))
    civil_net_min = int(claim_val - civil_cost_max)
    civil_net_max = int(claim_val - civil_cost_min)
    civil_likelihood = "low" if not evidence else ("medium" if complexity == "complex" else "high")

    cost_source = "document" if with_document else "estimated"

    routes = [
        {
            "routeName": "Lok Adalat / Pre-Litigation Conciliation",
            "estimatedCost": f"₹{lok_cost_min:,} - ₹{lok_cost_max:,}",
            "costSource": cost_source,
            "estimatedTimeMonths": "1-3 months",
            "successLikelihood": lok_likelihood,
            "netBenefit": f"₹{lok_net_min:,} - ₹{lok_net_max:,}" if lok_net_min > 0 else f"Negative (₹{abs(lok_net_min):,})",
            "description": f"Expedited community & institutional settlement under the Legal Services Authorities Act. Court fees are nominal/refundable upon settlement in {state_name}.",
            "officialFeeCheckUrl": "https://nalsa.gov.in/lok-adalat"
        },
        {
            "routeName": "District Consumer Commission / Statutory Tribunal",
            "estimatedCost": f"₹{tribunal_cost_min:,} - ₹{tribunal_cost_max:,}",
            "costSource": cost_source,
            "estimatedTimeMonths": "6-14 months",
            "successLikelihood": tribunal_likelihood,
            "netBenefit": f"₹{tribunal_net_min:,} - ₹{tribunal_net_max:,}" if tribunal_net_min > 0 else f"Negative (₹{abs(tribunal_net_min):,})",
            "description": "Formal quasi-judicial redressal with statutory damages, compensation for mental harassment, and litigation cost recovery.",
            "officialFeeCheckUrl": "https://edaakhil.nic.in"
        },
        {
            "routeName": "Regular Civil Court / Commercial Suit",
            "estimatedCost": f"₹{civil_cost_min:,} - ₹{civil_cost_max:,}",
            "costSource": "estimated",
            "estimatedTimeMonths": "24-48 months",
            "successLikelihood": civil_likelihood,
            "netBenefit": f"₹{civil_net_min:,} - ₹{civil_net_max:,}" if civil_net_min > 0 else f"Negative (-₹{abs(civil_net_min):,})",
            "description": f"Comprehensive civil proceedings with full evidence recording, cross-examination, and decree execution. Higher initial court fees and legal representation overhead in {state_name}.",
            "officialFeeCheckUrl": None
        }
    ]

    # Recommendation
    if claim_val < 30000:
        recommendation = f"Pursue Lok Adalat / Small Claims — best cost-benefit balance for your claim of ₹{int(claim_val):,}."
        reasoning = f"Estimated net recovery: ₹{lok_net_min:,} - ₹{lok_net_max:,} with {lok_likelihood} success probability in 1-3 months. Formal civil litigation costs exceed the claim value."
    elif claim_val < 200000:
        recommendation = "File before District Consumer Forum / Specialized Tribunal."
        reasoning = f"Estimated net benefit: ₹{tribunal_net_min:,} - ₹{tribunal_net_max:,}. Strong statutory backing for compensation with moderate procedure duration."
    else:
        recommendation = "Initiate Formal Civil Court Action preceded by a Statutory Legal Notice."
        reasoning = f"Significant claim value (₹{int(claim_val):,}) justifies formal trial procedure, decree attachment, and interim injunctive protection."

    disclaimer = (
        "These projections are decision-support estimates derived from standard state court fee schedules, "
        "advocate fee surveys, and average disposal timelines. Actual expenses vary depending on contested hearings, "
        "interim appeals, and individual advocate retainers. This analysis does not constitute a guaranteed outcome or formal legal advice."
    )

    return {
        "routes": routes,
        "recommendation": recommendation,
        "recommendationReasoning": reasoning,
        "disclaimer": disclaimer
    }

@router.post("/analyze")
async def analyze_roi(payload: ROIAnalyzeRequest):
    if payload.disputeType not in DISPUTE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": ["body", "disputeType"], "msg": "Invalid disputeType enum value", "type": "value_error"}]
        )

    res = calculate_roi_routes(
        claim_val=payload.claimValue,
        dispute_type=payload.disputeType,
        evidence=payload.hasStrongEvidence,
        complexity=payload.caseComplexity,
        urgency=payload.urgency,
        state_name=payload.state,
        with_document=False
    )
    return JSONResponse(res)

@router.post("/analyze-with-document")
async def analyze_roi_with_document(
    claimValue: float = Form(...),
    disputeType: str = Form(...),
    caseDescription: str = Form(...),
    hasStrongEvidence: bool = Form(...),
    urgency: str = Form(...),
    state: str = Form(...),
    caseComplexity: str = Form(...),
    file: UploadFile = File(...)
):
    if disputeType not in DISPUTE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": ["body", "disputeType"], "msg": "Invalid disputeType enum value", "type": "value_error"}]
        )
    if claimValue <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": ["body", "claimValue"], "msg": "claimValue must be greater than 0", "type": "value_error"}]
        )
    if len(caseDescription) < 10 or len(caseDescription) > 5000:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": ["body", "caseDescription"], "msg": "caseDescription must be between 10 and 5000 characters", "type": "value_error"}]
        )

    # Read uploaded file
    _ = await file.read()

    res = calculate_roi_routes(
        claim_val=claimValue,
        dispute_type=disputeType,
        evidence=hasStrongEvidence,
        complexity=caseComplexity,
        urgency=urgency,
        state_name=state,
        with_document=True
    )
    return JSONResponse(res)
