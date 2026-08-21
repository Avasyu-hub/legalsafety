"""Justice Router evaluation engine.

Architecture
------------
FORUM_KB maps dispute-type keywords to lists of ForumTemplate dataclasses.
The same fuzzy-match approach used by Rights Radar is used here.

Scoring dimensions (each 1-5, 5 = best for the user):
  cost     - filing fees + advocate cost (5 = free)
  time     - resolution speed (5 = days/weeks)
  risk     - chance of adverse outcome (5 = very low risk)
  effort   - paperwork / travel / advocate burden (5 = minimal)
  evidence - strength of evidence AVAILABLE IN THIS CASE (5 = very strong)

overallScore = round(cost*0.25 + time*0.25 + risk*0.20 + effort*0.15 + evidence*0.15) * 20
             => int 0-100.

The evidence dimension is computed at runtime from the case facts (amount,
respondent identity, keyEvents, missingData, Rights Radar uncertainty flags).
All other dimensions are static per forum.

Two-pass flow
-------------
Pass 1 (userInputs empty or missing):
  - Evidence scoring uses whatever is in the case.
  - If ANY forum needs additional inputs to score accurately, those questions
    are collected into needsInput. procedureSteps is returned as [].
  - recommendedRoute is still returned (best-guess).

Pass 2 (userInputs provided):
  - userInputs are merged into evidence scoring.
  - needsInput is None.
  - LLM generates case-specific procedureSteps for the recommendedRoute.

The LLM is ONLY called for procedureSteps on a complete pass. All scoring
and authority mapping is fully deterministic.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Callable

from app.models.legal_dna import ConfirmedLegalDNAResponse
from app.models.rights_radar import RightsRadarResponse
from app.models.justice_router import (
    JusticeRouterResponse,
    ProcedureStep,
    ScoredRoute,
)
from app.services.openrouter import generate_procedure_steps

# ---------------------------------------------------------------------------
# Scoring weights
# ---------------------------------------------------------------------------
_W_COST = 0.25
_W_TIME = 0.25
_W_RISK = 0.20
_W_EFFORT = 0.15
_W_EVIDENCE = 0.15


def _weighted_score(cost: int, time: int, risk: int, effort: int, evidence: int) -> int:
    raw = cost * _W_COST + time * _W_TIME + risk * _W_RISK + effort * _W_EFFORT + evidence * _W_EVIDENCE
    return min(100, max(0, round(raw * 20)))


# ---------------------------------------------------------------------------
# Evidence scoring helper
# ---------------------------------------------------------------------------

def _evidence_score(
    case: ConfirmedLegalDNAResponse,
    rights: RightsRadarResponse,
    user_inputs: dict[str, str],
    required_fields: list[str],
) -> int:
    """
    Score evidence quality for THIS case, 1-5.

    Starts at 5 and is downgraded for each weakness:
      - respondent is "Unknown" and the forum needs a named respondent: -2
      - amount is None and the forum needs a monetary amount: -1
      - each item in missingData that overlaps required_fields: -1 (max -2)
      - each low-confidence core field: -0.5 (rounded)
      - userInputs presence for a required field partially restores score: +1

    Clamps to [1, 5].
    """
    score = 5.0
    respondent_unknown = case.respondent.strip().lower() in ("unknown", "")
    amount_missing = case.amount is None

    # Resolve user inputs to see if they fill gaps
    inputs_lower = {k.lower(): v for k, v in user_inputs.items()}

    if "respondent" in required_fields and respondent_unknown:
        # Check if user has provided it
        if any("respondent" in k or "seller" in k or "identity" in k for k in inputs_lower):
            score -= 1  # partial restoration: was -2 without input
        else:
            score -= 2

    if "amount" in required_fields and amount_missing:
        if any("amount" in k or "money" in k or "paid" in k or "transaction" in k for k in inputs_lower):
            score -= 0  # user supplied it
        else:
            score -= 1

    # Missing data overlap
    missing_hits = sum(
        1 for m in case.missingData
        if any(rf in m.lower() for rf in required_fields)
    )
    score -= min(2, missing_hits * 0.75)

    # Low-confidence fields
    for conf_field in ("respondentConfidence", "amountConfidence", "claimantConfidence"):
        val = getattr(case, conf_field, None)
        if val == "low":
            score -= 0.5

    # Key events improve evidence
    if case.keyEvents:
        score += min(1.0, len(case.keyEvents) * 0.25)

    return max(1, min(5, round(score)))


# ---------------------------------------------------------------------------
# Forum Template
# ---------------------------------------------------------------------------

@dataclass
class ForumTemplate:
    forum_name: str
    description: str
    # Static base scores (evidence is computed at runtime)
    base_cost_score: int      # 5=free, 1=very expensive
    base_time_score: int      # 5=days, 1=years
    base_risk_score: int      # 5=low risk, 1=high risk
    base_effort_score: int    # 5=minimal, 1=heavy advocate burden
    # Evidence fields this forum specifically needs for reliable scoring
    required_evidence: list[str] = field(default_factory=list)
    # Question to ask user if required_evidence field is missing
    input_questions: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Forum Knowledge Base
# ---------------------------------------------------------------------------

FORUM_KB: dict[str, list[ForumTemplate]] = {

    "consumer": [
        ForumTemplate(
            forum_name="District Consumer Disputes Redressal Commission",
            description=(
                "The appropriate forum for consumer complaints up to Rs.50 lakh. "
                "Filing is low-cost, no advocate is mandatory, and the process is "
                "designed for ordinary citizens. Awards refunds, compensation, and "
                "can impose punitive fines."
            ),
            base_cost_score=4,
            base_time_score=2,
            base_risk_score=4,
            base_effort_score=3,
            required_evidence=["respondent", "amount"],
            input_questions=[
                "What is the full name or registered business name of the seller/respondent?",
                "What is the exact amount paid or relief sought (in rupees)?",
            ],
        ),
        ForumTemplate(
            forum_name="National Consumer Helpline (1800-11-4000)",
            description=(
                "Pre-litigation consumer mediation via the National Consumer Helpline. "
                "Free, fast, and can resolve disputes through conciliation within days. "
                "Best first step before formal filing."
            ),
            base_cost_score=5,
            base_time_score=5,
            base_risk_score=5,
            base_effort_score=5,
            required_evidence=[],
            input_questions=[],
        ),
        ForumTemplate(
            forum_name="Lok Adalat",
            description=(
                "Voluntary settlement forum run by State Legal Services Authorities. "
                "Free of charge, awards are final and binding, and no appeal lies. "
                "Excellent for cases where both parties may settle."
            ),
            base_cost_score=5,
            base_time_score=4,
            base_risk_score=4,
            base_effort_score=4,
            required_evidence=["respondent"],
            input_questions=[
                "What is the full name or contact details of the respondent for service of notice?",
            ],
        ),
    ],

    "fraud": [
        ForumTemplate(
            forum_name="National Cybercrime Reporting Portal (cybercrime.gov.in)",
            description=(
                "Online portal for reporting financial and cybercrime fraud directly to "
                "law enforcement. Complaints are triaged to the relevant Cyber Crime Cell. "
                "Particularly effective for UPI/payment fraud when filed promptly. "
                "Helpline: 1930."
            ),
            base_cost_score=5,
            base_time_score=4,
            base_risk_score=5,
            base_effort_score=5,
            required_evidence=["transaction"],
            input_questions=[
                "Do you have a UPI transaction ID, UTR number, or screenshot of the payment?",
                "Do you have the seller's phone number, UPI ID, or bank account details?",
            ],
        ),
        ForumTemplate(
            forum_name="Police Station - FIR (BNS Section 316 - Cheating)",
            description=(
                "A First Information Report under Bharatiya Nyaya Sanhita Section 316 "
                "(cheating) with optional Section 318(4) (cheating by impersonation). "
                "Initiates a criminal investigation; can lead to arrest and asset recovery. "
                "Stronger when the respondent is identified."
            ),
            base_cost_score=5,
            base_time_score=3,
            base_risk_score=3,
            base_effort_score=3,
            required_evidence=["respondent", "transaction"],
            input_questions=[
                "Do you have the seller's phone number, UPI ID, Instagram handle, or any identifying information?",
                "Do you have the UPI transaction reference number or a screenshot of the payment?",
            ],
        ),
        ForumTemplate(
            forum_name="RBI Integrated Ombudsman (cms.rbi.org.in)",
            description=(
                "Redressal for complaints against regulated payment system operators "
                "(banks, UPI apps). Applicable when the payment platform failed to act "
                "on a fraud complaint within 30 days. Free filing; decisions are binding "
                "on the regulated entity."
            ),
            base_cost_score=5,
            base_time_score=3,
            base_risk_score=4,
            base_effort_score=4,
            required_evidence=["transaction"],
            input_questions=[
                "Have you already raised a complaint with the UPI app or bank and received no resolution within 30 days?",
                "What is the name of the UPI app or bank used for the transaction?",
            ],
        ),
        ForumTemplate(
            forum_name="UPI Chargeback via Payment App / Bank",
            description=(
                "Dispute raised directly through the UPI app (PhonePe, Google Pay, "
                "Paytm) or your bank for an unauthorised or fraudulent transaction. "
                "Must be raised within the NPCI dispute window (45-120 days). "
                "The fastest possible financial recovery if eligible."
            ),
            base_cost_score=5,
            base_time_score=5,
            base_risk_score=3,
            base_effort_score=5,
            required_evidence=["transaction"],
            input_questions=[
                "What is the UPI transaction ID (UTR/reference number)?",
                "Which UPI app or bank did you use to make the payment?",
            ],
        ),
    ],

    "cybercrime": [
        ForumTemplate(
            forum_name="National Cybercrime Reporting Portal (cybercrime.gov.in)",
            description=(
                "Central portal for all cybercrime complaints. Covers hacking, "
                "phishing, online harassment, impersonation, and financial fraud. "
                "Complaints routed to state Cyber Crime Cells."
            ),
            base_cost_score=5,
            base_time_score=4,
            base_risk_score=5,
            base_effort_score=5,
            required_evidence=["transaction"],
            input_questions=[
                "Do you have screenshots, URLs, or digital evidence of the cybercrime?",
            ],
        ),
        ForumTemplate(
            forum_name="State Cyber Crime Cell (Police)",
            description=(
                "Specialised police unit for cybercrime investigation. Can issue "
                "requests to platforms for account information and initiate criminal "
                "action under the IT Act 2000 and BNS 2023."
            ),
            base_cost_score=5,
            base_time_score=3,
            base_risk_score=3,
            base_effort_score=3,
            required_evidence=["respondent"],
            input_questions=[
                "Do you have any identifying information about the offender (handle, number, email)?",
            ],
        ),
    ],

    "landlord": [
        ForumTemplate(
            forum_name="Rent Authority / Rent Controller",
            description=(
                "Quasi-judicial authority under State Rent Control Acts and the "
                "Model Tenancy Act 2021. Handles security deposit refund disputes, "
                "illegal eviction, and unlawful rent hikes. Free filing, faster than civil court."
            ),
            base_cost_score=5,
            base_time_score=3,
            base_risk_score=4,
            base_effort_score=4,
            required_evidence=["respondent", "amount"],
            input_questions=[
                "Do you have a written tenancy/lease agreement?",
                "What is the exact security deposit amount withheld?",
            ],
        ),
        ForumTemplate(
            forum_name="Civil Court (Injunction / Recovery Suit)",
            description=(
                "File a civil suit for recovery of dues or an injunction against "
                "unlawful dispossession. Slower and costlier than the Rent Authority "
                "but can award damages and enforce court orders through execution."
            ),
            base_cost_score=2,
            base_time_score=1,
            base_risk_score=3,
            base_effort_score=2,
            required_evidence=["respondent", "amount"],
            input_questions=[
                "Do you have a signed lease agreement and rent receipts as evidence?",
            ],
        ),
        ForumTemplate(
            forum_name="Lok Adalat",
            description=(
                "Free, voluntary mediation. Very effective for landlord-tenant "
                "disputes where both parties may prefer a negotiated settlement "
                "over adversarial proceedings."
            ),
            base_cost_score=5,
            base_time_score=4,
            base_risk_score=5,
            base_effort_score=5,
            required_evidence=["respondent"],
            input_questions=[
                "What is the landlord's full name and contact information?",
            ],
        ),
    ],

    "property": [
        ForumTemplate(
            forum_name="Civil Court (Injunction / Title Suit)",
            description=(
                "Appropriate forum for property title disputes, illegal dispossession, "
                "and breach of sale agreements. Can issue urgent ex-parte injunctions "
                "to preserve status quo."
            ),
            base_cost_score=2,
            base_time_score=1,
            base_risk_score=3,
            base_effort_score=2,
            required_evidence=["respondent", "amount"],
            input_questions=[
                "Do you have the title deed, sale agreement, or property registration documents?",
            ],
        ),
        ForumTemplate(
            forum_name="State RERA Authority",
            description=(
                "Real Estate Regulatory Authority for disputes involving registered "
                "real estate projects (builders, developers). Faster than civil courts "
                "for flat/plot buyers."
            ),
            base_cost_score=3,
            base_time_score=3,
            base_risk_score=4,
            base_effort_score=3,
            required_evidence=["respondent", "amount"],
            input_questions=[
                "Is the property part of a RERA-registered project? What is the RERA registration number?",
            ],
        ),
    ],

    "employment": [
        ForumTemplate(
            forum_name="Labour Commissioner / Inspector",
            description=(
                "First point of contact for wage theft, unpaid dues, and workplace "
                "violations. Free to approach; the Commissioner can call both parties "
                "for conciliation."
            ),
            base_cost_score=5,
            base_time_score=3,
            base_risk_score=5,
            base_effort_score=4,
            required_evidence=["respondent"],
            input_questions=[
                "Do you have pay slips, offer letter, or any written proof of employment?",
            ],
        ),
        ForumTemplate(
            forum_name="Labour Court / Industrial Tribunal",
            description=(
                "Adjudicatory forum for wrongful termination, retrenchment disputes, "
                "and unfair labour practices. Applicable primarily to employees in "
                "formal establishments covered by the Industrial Disputes Act 1947."
            ),
            base_cost_score=3,
            base_time_score=2,
            base_risk_score=3,
            base_effort_score=2,
            required_evidence=["respondent", "amount"],
            input_questions=[
                "Do you have documentary evidence of your employment terms and the basis for the dispute?",
            ],
        ),
    ],
}

# Alias mapping (same pattern as Rights Radar)
_ALIASES: dict[str, str] = {
    "online purchase": "consumer",
    "e-commerce": "consumer",
    "ecommerce": "consumer",
    "shopping": "consumer",
    "upi": "fraud",
    "online fraud": "fraud",
    "cyber fraud": "fraud",
    "phishing": "cybercrime",
    "hacking": "cybercrime",
    "tenant": "landlord",
    "rent": "landlord",
    "eviction": "landlord",
    "workplace": "employment",
    "salary": "employment",
    "wages": "employment",
    "termination": "employment",
}


def _match_forums(dispute_type: str) -> list[ForumTemplate]:
    """Return all ForumTemplates matching the dispute_type, deduped by forum_name."""
    normalised = dispute_type.lower().strip()
    resolved_keys: set[str] = set()

    for alias, target in _ALIASES.items():
        if re.search(re.escape(alias), normalised):
            resolved_keys.add(target)
    for kb_key in FORUM_KB:
        if re.search(re.escape(kb_key), normalised):
            resolved_keys.add(kb_key)

    # Fallback
    if not resolved_keys:
        resolved_keys.add("consumer")

    seen_names: set[str] = set()
    forums: list[ForumTemplate] = []
    for key in resolved_keys:
        for ft in FORUM_KB.get(key, []):
            if ft.forum_name not in seen_names:
                forums.append(ft)
                seen_names.add(ft.forum_name)
    return forums


def _collect_needs_input(
    forums: list[ForumTemplate],
    case: ConfirmedLegalDNAResponse,
    user_inputs: dict[str, str],
) -> list[str]:
    """Gather questions whose answers are needed but not yet supplied."""
    questions: list[str] = []
    seen: set[str] = set()
    inputs_lower = {k.lower(): v for k, v in user_inputs.items()}

    for ft in forums:
        for req_field, question in zip(ft.required_evidence, ft.input_questions):
            if question in seen:
                continue
            # Check if the case already has this field
            if req_field == "respondent" and case.respondent.strip().lower() not in ("unknown", ""):
                continue
            if req_field == "amount" and case.amount is not None:
                continue
            if req_field == "transaction" and case.keyEvents:
                continue
            # Check if user has already answered it
            if any(req_field in k or question[:20].lower() in k for k in inputs_lower):
                continue
            questions.append(question)
            seen.add(question)

    return questions


def _score_forums(
    forums: list[ForumTemplate],
    case: ConfirmedLegalDNAResponse,
    rights: RightsRadarResponse,
    user_inputs: dict[str, str],
) -> list[ScoredRoute]:
    routes: list[ScoredRoute] = []
    for ft in forums:
        ev_score = _evidence_score(case, rights, user_inputs, ft.required_evidence)
        overall = _weighted_score(
            ft.base_cost_score,
            ft.base_time_score,
            ft.base_risk_score,
            ft.base_effort_score,
            ev_score,
        )
        routes.append(
            ScoredRoute(
                forumName=ft.forum_name,
                description=ft.description,
                costScore=ft.base_cost_score,
                timeScore=ft.base_time_score,
                riskScore=ft.base_risk_score,
                effortScore=ft.base_effort_score,
                evidenceScore=ev_score,
                overallScore=overall,
            )
        )
    routes.sort(key=lambda r: r.overallScore, reverse=True)
    return routes


# ---------------------------------------------------------------------------
# LLM Procedure Step Generation
# ---------------------------------------------------------------------------

_PROCEDURE_SYSTEM_PROMPT = """You are a legal procedure assistant for Nyaya360, an Indian legal-tech platform.
Given a confirmed legal case and a specific forum, generate the exact step-by-step
procedure the user must follow to file their complaint or take action.

Return ONLY a valid JSON object with a single key "steps" containing an array.
Each element must have exactly these keys:
  stepNumber (integer, starting at 1),
  action (string: specific, concrete, actionable instruction),
  expectedDuration (string or null: realistic time estimate).

Maximum 10 steps. Be concrete: include portal URLs (e.g. cybercrime.gov.in,
edaakhil.nic.in, cms.rbi.org.in), form names (e.g. Form 1 Consumer Complaint),
document names (e.g. UPI transaction screenshot, Aadhaar), and exact office names.
End the last step with a note that this is NOT legal advice and outcomes depend
on evidence and jurisdiction.
Do not use generic template language -- tailor each step to the specific case facts provided."""


async def _generate_steps_from_llm(
    case: ConfirmedLegalDNAResponse,
    rights: RightsRadarResponse,
    forum_name: str,
    user_inputs: dict[str, str],
) -> list[ProcedureStep]:
    """Call the LLM to generate case-specific procedure steps."""
    user_payload = json.dumps(
        {
            "forum": forum_name,
            "disputeType": case.disputeType,
            "claimant": case.claimant,
            "respondent": case.respondent,
            "amount": case.amount,
            "keyEvents": [e.model_dump() for e in case.keyEvents],
            "currentStatus": case.currentStatus,
            "missingData": case.missingData,
            "applicableRights": [
                r.name for r in rights.rights if r.category == "green"
            ],
            "userSuppliedContext": user_inputs,
        },
        ensure_ascii=False,
    )
    raw_steps = await generate_procedure_steps(_PROCEDURE_SYSTEM_PROMPT, user_payload)
    validated: list[ProcedureStep] = []
    for i, raw in enumerate(raw_steps, start=1):
        if not isinstance(raw, dict):
            continue
        try:
            step = ProcedureStep(
                stepNumber=raw.get("stepNumber", i),
                action=str(raw.get("action", "")),
                expectedDuration=raw.get("expectedDuration"),
            )
            validated.append(step)
        except Exception:
            continue
    return validated


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def route_case(
    case: ConfirmedLegalDNAResponse,
    rights: RightsRadarResponse,
    user_inputs: dict[str, str] | None = None,
) -> JusticeRouterResponse:
    """Evaluate all applicable forums and produce ranked routes with procedure steps.

    Parameters
    ----------
    case:
        Confirmed Legal DNA record.
    rights:
        Rights Radar analysis for the same case.
    user_inputs:
        Optional dict of answers from the user (second-pass call).

    Returns
    -------
    JusticeRouterResponse
        If needsInput is non-empty, procedureSteps is [] -- caller should
        surface the questions and call again with userInputs filled.
    """
    user_inputs = user_inputs or {}
    forums = _match_forums(case.disputeType)
    scored_routes = _score_forums(forums, case, rights, user_inputs)
    recommended = scored_routes[0].forumName if scored_routes else "District Consumer Disputes Redressal Commission"

    needs_input = _collect_needs_input(forums, case, user_inputs)

    if needs_input:
        return JusticeRouterResponse(
            routes=scored_routes,
            recommendedRoute=recommended,
            procedureSteps=[],
            needsInput=needs_input,
        )

    # Full pass: generate LLM procedure steps
    procedure_steps = await _generate_steps_from_llm(case, rights, recommended, user_inputs)

    return JusticeRouterResponse(
        routes=scored_routes,
        recommendedRoute=recommended,
        procedureSteps=procedure_steps,
        needsInput=None,
    )
