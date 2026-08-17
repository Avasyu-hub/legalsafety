"""Rights Radar evaluation engine.

Architecture
------------
The knowledge base is a dict keyed by *normalised dispute-type string*.
Lookup is fuzzy: we check whether any KB key appears as a substring of the
incoming disputeType (case-insensitive).  This means a disputeType of
"online purchase fraud" matches the "online fraud" and "consumer complaint"
buckets simultaneously, so the user gets every relevant rule.

Each bucket is a list of RuleTemplate dataclass instances.  A RuleTemplate
carries:
  - name / base_category / explanation / relevant_law  – static content.
  - condition(case) -> category | None   – optional override.  Return None
    to suppress the rule for this specific case.  Return a different category
    string to override base_category based on live facts (e.g. amount, dates).
  - uncertainty_fields  – list of (field_name, confidence_field) pairs; when
    confidence_field is "low" an actionable flag is appended automatically.

To swap in a real knowledge base later, replace KNOWLEDGE_BASE with a loader
that returns the same dict[str, list[RuleTemplate]] structure.

DISCLAIMER NOTE
---------------
Every explanation string includes an explicit non-advice disclaimer.  The
evaluator additionally appends a top-level note to uncertaintyFlags when any
right is green-categorised so callers are never left thinking green = certain.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Literal

from app.models.legal_dna import ConfirmedLegalDNAResponse
from app.models.rights_radar import EvaluatedRight, RightsRadarResponse

Category = Literal["green", "yellow", "red"]
_DISCLAIMER = (
    " \u2014 This assessment is based on pattern-matching against known Indian legal frameworks "
    "and is NOT certified legal advice. Consult a qualified advocate before taking action."
)


@dataclass
class RuleTemplate:
    name: str
    base_category: Category
    explanation: str
    relevant_law: str | None = None
    condition: Callable[[ConfirmedLegalDNAResponse], Category | None] | None = None
    # list of (human_label, confidence_field_name) pairs
    uncertainty_fields: list[tuple[str, str]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helper condition factories (kept pure so they are easy to unit-test)
# ---------------------------------------------------------------------------

def _amount_below(threshold: float) -> Callable[[ConfirmedLegalDNAResponse], Category | None]:
    """Green when amount is known & below threshold, yellow when unknown, red when above."""
    def _check(case: ConfirmedLegalDNAResponse) -> Category | None:
        if case.amount is None:
            return "yellow"
        return "green" if case.amount <= threshold else "red"
    return _check


def _amount_above(threshold: float) -> Callable[[ConfirmedLegalDNAResponse], Category | None]:
    def _check(case: ConfirmedLegalDNAResponse) -> Category | None:
        if case.amount is None:
            return "yellow"
        return "green" if case.amount >= threshold else "red"
    return _check


def _respondent_known(case: ConfirmedLegalDNAResponse) -> Category | None:
    """Suppress (None) if respondent is literally 'Unknown'."""
    if case.respondent.strip().lower() == "unknown":
        return None
    return None  # rule still shown; condition is purely suppression-based -- use base_category


def _respondent_unknown_makes_yellow(case: ConfirmedLegalDNAResponse) -> Category | None:
    if case.respondent.strip().lower() == "unknown":
        return "yellow"
    return "green"


def _has_key_events(case: ConfirmedLegalDNAResponse) -> Category | None:
    return "green" if case.keyEvents else "yellow"


# ---------------------------------------------------------------------------
# Knowledge Base
# ---------------------------------------------------------------------------

# The outer key is a *keyword* that is matched against the normalised
# disputeType string.  Multiple keys can fire for one case (see _match_buckets).

KNOWLEDGE_BASE: dict[str, list[RuleTemplate]] = {

    # -----------------------------------------------------------------------
    # Consumer Complaint (including online purchase / e-commerce fraud)
    # -----------------------------------------------------------------------
    "consumer": [
        RuleTemplate(
            name="Right to File a Consumer Complaint",
            base_category="green",
            explanation=(
                "Under the Consumer Protection Act 2019, any person who buys goods or hires "
                "services for consideration is a 'consumer' and may file a complaint before "
                "the appropriate Consumer Disputes Redressal Commission (District / State / "
                "National level depending on claim value). Online purchases via social-media "
                "sellers are explicitly covered" + _DISCLAIMER
            ),
            relevant_law="Consumer Protection Act, 2019 – Section 2(7), Section 35",
            condition=_respondent_unknown_makes_yellow,
            uncertainty_fields=[
                ("Respondent identity", "respondentConfidence"),
                ("Transaction amount", "amountConfidence"),
            ],
        ),
        RuleTemplate(
            name="Jurisdiction: District Commission (up to ₹50 lakh)",
            base_category="green",
            explanation=(
                "If the claim value does not exceed ₹50 lakh, the District Consumer Disputes "
                "Redressal Commission has jurisdiction. Filing fees are nominal and no advocate "
                "is strictly required" + _DISCLAIMER
            ),
            relevant_law="Consumer Protection Act, 2019 – Section 34",
            condition=_amount_below(5_000_000),
            uncertainty_fields=[("Transaction amount", "amountConfidence")],
        ),
        RuleTemplate(
            name="Right to Refund / Replacement for Deficient Service",
            base_category="green",
            explanation=(
                "Non-delivery of a paid-for product constitutes a 'deficiency in service' "
                "under Section 2(11) of the Consumer Protection Act 2019, entitling the "
                "consumer to a full refund, replacement, or compensation as ordered by the "
                "Commission" + _DISCLAIMER
            ),
            relevant_law="Consumer Protection Act, 2019 – Section 2(11), Section 39(1)(b)",
        ),
        RuleTemplate(
            name="Right to Seek Compensation for Unfair Trade Practice",
            base_category="green",
            explanation=(
                "Advertising a product, accepting payment, and then blocking the buyer without "
                "delivery is an 'unfair trade practice' under Section 2(47) of the Consumer "
                "Protection Act 2019, which allows the Commission to award additional "
                "compensation beyond the refund amount" + _DISCLAIMER
            ),
            relevant_law="Consumer Protection Act, 2019 – Section 2(47), Section 39(1)(d)",
        ),
        RuleTemplate(
            name="Limitation Period (2 Years from Cause of Action)",
            base_category="yellow",
            explanation=(
                "A consumer complaint must be filed within 2 years of the date on which the "
                "cause of action arose. If the date of the transaction or non-delivery cannot "
                "be established, the timeliness of any filing remains uncertain" + _DISCLAIMER
            ),
            relevant_law="Consumer Protection Act, 2019 – Section 69",
            uncertainty_fields=[("Key event dates", "currentStatusConfidence")],
        ),
        RuleTemplate(
            name="E-Commerce Platform Liability",
            base_category="yellow",
            explanation=(
                "The Consumer Protection (E-Commerce) Rules 2020 impose obligations on "
                "e-commerce entities. However, informal Instagram / WhatsApp sellers may not "
                "qualify as 'e-commerce entities' under the Rules, which could limit platform "
                "liability. Applicability depends on whether the seller operated through a "
                "registered marketplace" + _DISCLAIMER
            ),
            relevant_law="Consumer Protection (E-Commerce) Rules, 2020 – Rule 4 & 5",
        ),
    ],

    # -----------------------------------------------------------------------
    # Online / UPI / Payment Fraud (cybercrime angle)
    # -----------------------------------------------------------------------
    "fraud": [
        RuleTemplate(
            name="Right to File FIR for Cheating / Fraud",
            base_category="green",
            explanation=(
                "Accepting money and wilfully not delivering goods constitutes 'cheating' "
                "under Section 316 of the Bharatiya Nyaya Sanhita (BNS) 2023 (formerly "
                "IPC Section 420). A First Information Report (FIR) can be filed at the "
                "nearest police station or online via the National Cybercrime Reporting "
                "Portal (cybercrime.gov.in)" + _DISCLAIMER
            ),
            relevant_law="Bharatiya Nyaya Sanhita, 2023 – Section 316 (cheating)",
            condition=_respondent_unknown_makes_yellow,
            uncertainty_fields=[("Respondent identity", "respondentConfidence")],
        ),
        RuleTemplate(
            name="Cybercrime Complaint (Online Financial Fraud)",
            base_category="green",
            explanation=(
                "Online payment fraud via UPI is reportable on the National Cybercrime "
                "Reporting Portal (cybercrime.gov.in) or the national helpline 1930.  "
                "If reported promptly (ideally within 24–48 hours of the fraud), banks "
                "and payment processors may freeze the fraudulent account and initiate a "
                "reversal process" + _DISCLAIMER
            ),
            relevant_law="Information Technology Act, 2000 – Section 66C & 66D; MHA Cybercrime Division",
        ),
        RuleTemplate(
            name="UPI / Payment Grievance via RBI Ombudsman",
            base_category="yellow",
            explanation=(
                "If the UPI payment platform (e.g. PhonePe, GPay, Paytm) failed to act "
                "on a fraud complaint, the RBI Integrated Ombudsman Scheme (cms.rbi.org.in) "
                "offers redressal. Applicability depends on whether the platform was notified "
                "and failed to respond within 30 days" + _DISCLAIMER
            ),
            relevant_law="RBI Integrated Ombudsman Scheme, 2021",
        ),
        RuleTemplate(
            name="Right to Raise Chargeback / UPI Dispute",
            base_category="yellow",
            explanation=(
                "UPI transactions can be disputed through the sending bank or payment app "
                "within the NPCI dispute window (generally 45–120 days from transaction date). "
                "Success is not guaranteed and depends on the bank's investigation" + _DISCLAIMER
            ),
            relevant_law="NPCI UPI Dispute & Chargeback Mechanism",
            uncertainty_fields=[("Transaction amount", "amountConfidence")],
        ),
    ],

    # -----------------------------------------------------------------------
    # Cybercrime (broader -- phishing, data theft, harassment)
    # -----------------------------------------------------------------------
    "cybercrime": [
        RuleTemplate(
            name="Right to Report Under IT Act",
            base_category="green",
            explanation=(
                "Crimes involving computers, networks, or electronic payment systems are "
                "covered by the Information Technology Act 2000 and its amendments. "
                "Complaints may be filed with the state Cyber Crime Cell or the National "
                "Cybercrime Reporting Portal" + _DISCLAIMER
            ),
            relevant_law="Information Technology Act, 2000 – Section 66, 66C, 66D, 67",
        ),
        RuleTemplate(
            name="Right to Seek Account Blocking (Social-Media Impersonation)",
            base_category="yellow",
            explanation=(
                "If a fraudulent seller created a fake identity or impersonated a business, "
                "Section 318(4) BNS (cheating by impersonation) applies. Platforms can be "
                "served legal notices to take down the account. Effectiveness depends on "
                "whether the impersonated entity can be identified" + _DISCLAIMER
            ),
            relevant_law="Bharatiya Nyaya Sanhita, 2023 – Section 318(4)",
        ),
    ],

    # -----------------------------------------------------------------------
    # Landlord-Tenant
    # -----------------------------------------------------------------------
    "landlord": [
        RuleTemplate(
            name="Security Deposit Refund Right",
            base_category="green",
            explanation=(
                "Under most state Rent Control Acts and the Model Tenancy Act 2021 (where "
                "adopted), a landlord must refund the security deposit within 30 days of "
                "vacating, after deducting legitimate dues. Wrongful withholding entitles the "
                "tenant to approach the Rent Authority" + _DISCLAIMER
            ),
            relevant_law="Model Tenancy Act, 2021 – Section 11; State Rent Control Acts",
        ),
        RuleTemplate(
            name="Protection Against Arbitrary Eviction",
            base_category="green",
            explanation=(
                "A landlord cannot evict a tenant without following the procedure prescribed "
                "by the applicable State Rent Control Act or the Model Tenancy Act. Forcible "
                "eviction or lock-out without a court/authority order is illegal" + _DISCLAIMER
            ),
            relevant_law="Model Tenancy Act, 2021 – Section 37; State Rent Control Acts",
        ),
        RuleTemplate(
            name="Right to Essential Services",
            base_category="green",
            explanation=(
                "A landlord cannot cut off electricity, water, or other essential services "
                "as a means of forcing eviction. Doing so is an offence under most state "
                "Rent Control legislation" + _DISCLAIMER
            ),
            relevant_law="Model Tenancy Act, 2021 – Section 38",
        ),
        RuleTemplate(
            name="Limitation: Written Rental Agreement Required",
            base_category="yellow",
            explanation=(
                "Rights under the Model Tenancy Act 2021 are easiest to enforce when a "
                "registered written tenancy agreement exists. Without one, establishing the "
                "agreed rent and deposit becomes more difficult, weakening the claim" + _DISCLAIMER
            ),
            relevant_law="Model Tenancy Act, 2021 – Section 4",
            uncertainty_fields=[("Respondent identity", "respondentConfidence")],
        ),
    ],

    # -----------------------------------------------------------------------
    # Property Dispute
    # -----------------------------------------------------------------------
    "property": [
        RuleTemplate(
            name="Right to Injunction Against Illegal Dispossession",
            base_category="green",
            explanation=(
                "A civil court can grant a temporary or permanent injunction preventing "
                "unlawful interference with possession of property under Order XXXIX of the "
                "CPC. Immediate relief is possible through an ex-parte ad-interim injunction "
                "in urgent cases" + _DISCLAIMER
            ),
            relevant_law="Code of Civil Procedure, 1908 – Order XXXIX Rule 1 & 2",
        ),
        RuleTemplate(
            name="Right to File for Specific Performance",
            base_category="yellow",
            explanation=(
                "If a registered sale / agreement to sell exists and the other party refuses "
                "to honour it, a suit for specific performance may be filed within 3 years "
                "from the date fixed for performance" + _DISCLAIMER
            ),
            relevant_law="Specific Relief Act, 1963 – Section 10; Limitation Act, 1963 – Article 54",
            uncertainty_fields=[("Transaction amount", "amountConfidence")],
        ),
        RuleTemplate(
            name="Limitation: 12 Years for Adverse Possession",
            base_category="red",
            explanation=(
                "If the opposing party has been in continuous, open, and hostile possession "
                "of the disputed property for 12 years or more, they may acquire title by "
                "adverse possession, which could bar the claimant's case entirely" + _DISCLAIMER
            ),
            relevant_law="Limitation Act, 1963 – Article 65",
        ),
    ],

    # -----------------------------------------------------------------------
    # Employment / Workplace
    # -----------------------------------------------------------------------
    "employment": [
        RuleTemplate(
            name="Right to Dues Upon Termination",
            base_category="green",
            explanation=(
                "Employees are entitled to unpaid wages, earned leave encashment, and (where "
                "applicable) gratuity upon termination. Claims can be filed before the Labour "
                "Commissioner or Labour Court" + _DISCLAIMER
            ),
            relevant_law="Payment of Wages Act, 1936; Payment of Gratuity Act, 1972",
        ),
        RuleTemplate(
            name="Protection Against Wrongful Dismissal (Formal Sector)",
            base_category="yellow",
            explanation=(
                "If employed in a formal establishment with 100+ workers, termination without "
                "government permission may be invalid under the Industrial Disputes Act 1947. "
                "Applicability depends on the establishment size and employment type" + _DISCLAIMER
            ),
            relevant_law="Industrial Disputes Act, 1947 – Section 25-N",
            uncertainty_fields=[("Respondent identity", "respondentConfidence")],
        ),
    ],
}

# -----------------------------------------------------------------------
# Alias expansions (maps additional keyword → existing bucket key)
# -----------------------------------------------------------------------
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


def _match_buckets(dispute_type: str) -> list[list[RuleTemplate]]:
    """Return all KB buckets whose key appears in the normalised dispute_type."""
    normalised = dispute_type.lower().strip()
    matched: list[list[RuleTemplate]] = []
    seen_keys: set[str] = set()

    # Resolve aliases first
    resolved_keys: set[str] = set()
    for alias, target in _ALIASES.items():
        if re.search(re.escape(alias), normalised):
            resolved_keys.add(target)

    # Direct KB key match
    for kb_key in KNOWLEDGE_BASE:
        if re.search(re.escape(kb_key), normalised):
            resolved_keys.add(kb_key)

    for key in resolved_keys:
        if key not in seen_keys and key in KNOWLEDGE_BASE:
            matched.append(KNOWLEDGE_BASE[key])
            seen_keys.add(key)

    # Fallback: if nothing matched, return consumer bucket as a generic safety net
    if not matched:
        matched.append(KNOWLEDGE_BASE["consumer"])

    return matched


def _build_uncertainty_flags(case: ConfirmedLegalDNAResponse, rules: list[RuleTemplate]) -> list[str]:
    """Collect uncertainty flags from all matched rules and low-confidence fields."""
    flags: list[str] = []
    seen: set[str] = set()

    # Per-rule declared uncertainty fields
    for rule in rules:
        for human_label, conf_field in rule.uncertainty_fields:
            conf_value = getattr(case, conf_field, None)
            if conf_value == "low":
                msg = f"{human_label} has low confidence -- verify this before filing."
                if msg not in seen:
                    flags.append(msg)
                    seen.add(msg)

    # Global sweep: any low-confidence core field not yet flagged
    global_checks = [
        ("respondentConfidence", "Respondent identity"),
        ("claimantConfidence", "Claimant identity"),
        ("amountConfidence", "Transaction or claim amount"),
        ("disputeTypeConfidence", "Dispute type classification"),
        ("currentStatusConfidence", "Current case status"),
    ]
    for conf_field, label in global_checks:
        conf_value = getattr(case, conf_field, None)
        if conf_value == "low":
            msg = f"{label} has low confidence -- verify this before filing."
            if msg not in seen:
                flags.append(msg)
                seen.add(msg)

    # Missing-data items become flags too
    for missing in case.missingData:
        msg = f"Missing information: {missing} -- this may affect the strength of your case."
        if msg not in seen:
            flags.append(msg)
            seen.add(msg)

    return flags


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def evaluate_rights(case: ConfirmedLegalDNAResponse) -> RightsRadarResponse:
    """Evaluate applicable Indian legal rights for the given confirmed case.

    Parameters
    ----------
    case:
        A ConfirmedLegalDNAResponse (confirmed=True) from the Legal DNA module.

    Returns
    -------
    RightsRadarResponse
        Structured list of rights with categories and uncertainty flags.
    """
    buckets = _match_buckets(case.disputeType)
    all_rules: list[RuleTemplate] = [rule for bucket in buckets for rule in bucket]

    evaluated: list[EvaluatedRight] = []
    seen_names: set[str] = set()

    for rule in all_rules:
        if rule.name in seen_names:
            continue

        # Determine category
        if rule.condition is not None:
            override = rule.condition(case)
            if override is None:
                # Rule suppressed for this case
                continue
            category = override
        else:
            category = rule.base_category

        evaluated.append(
            EvaluatedRight(
                name=rule.name,
                category=category,
                explanation=rule.explanation,
                relevantLaw=rule.relevant_law,
            )
        )
        seen_names.add(rule.name)

    uncertainty_flags = _build_uncertainty_flags(case, all_rules)

    # Add a top-level notice whenever green rights are present
    if any(r.category == "green" for r in evaluated):
        uncertainty_flags.insert(
            0,
            "One or more rights are marked 'green' (applicable). This reflects pattern-matching "
            "against known legal rules and does NOT guarantee success. Outcomes depend on evidence, "
            "jurisdiction, and judicial discretion.",
        )

    return RightsRadarResponse(rights=evaluated, uncertaintyFlags=uncertainty_flags)
