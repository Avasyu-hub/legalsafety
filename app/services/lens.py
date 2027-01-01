"""LegalLens: explain a contract in plain words, flag risky clauses and missing protections."""
from __future__ import annotations

import re

from app.services import ai
from app.services.deadlines import for_document
from app.services.textparse import find_amounts, split_sentences

# id, title, severity(1-3), pattern, why it matters, law, what to ask for
CLAUSES = (
    ("non_compete", "Ban on working elsewhere after you leave", 3, r"non[- ]?compet|shall not.{0,80}(compet(e|ing)|engage in (any )?(similar|same)|join (any )?competitor)", "It tries to stop you earning a living after this contract ends.", "Indian Contract Act 1872, s.27: such bans after the contract ends are generally void.", "Delete it, or limit it to the period you are employed. Keep only a confidentiality clause."),
    ("bond", "Employment bond or training cost recovery", 2, r"(service|employment|training) bond|(liquidated damages|recover).{0,80}training|leaves? before.{0,60}(month|year).{0,80}(pay|liable)", "You may be asked to pay if you leave early.", "Indian Contract Act 1872, s.74: only reasonable compensation for real loss can be recovered.", "Ask for a fixed, itemised training cost that reduces every month."),
    ("unlimited_liability", "You carry unlimited responsibility", 3, r"unlimited liab|indemnif\w+.{0,160}(any and all|all (loss|claims|damages))|hold harmless", "You could owe far more than this contract is worth.", "Indian Contract Act 1872, s.124", "Make it mutual, limit it to losses you cause, and cap it at the fees paid."),
    ("one_sided_exit", "Only the other side can end it easily", 3, r"(landlord|lessor|licensor|company|employer|client|first party).{0,60}may terminate.{0,80}(any time|without (notice|cause|reason|assigning)|sole discretion|immediate)", "They can walk away at once, while you cannot.", "Consumer Protection Act 2019, s.2(46) treats some one-sided terms as unfair contracts, where you are a consumer.", "Ask for the same notice period for both sides."),
    ("vacate", "You can be told to leave at once", 3, r"(vacate|leave|hand ?over|evict\w*).{0,80}(immediately|forthwith|on demand|without (any |prior )?notice|at any time)", "You could lose your home with no time to find another.", "Model Tenancy Act 2021, s.21 where adopted, and state rent laws: eviction needs notice and an order.", "Ask for at least one or two months' written notice, except for serious breach."),
    ("on_demand", "Full loan can be called back at any time", 3, r"(repay\w*|recall\w*|entire (loan|amount)).{0,80}(on demand|any time|without (any |prior )?notice)", "You may have to pay everything back suddenly.", "RBI fair practice rules ask regulated lenders to give notice before recall.", "Allow recall only after a missed payment and written notice."),
    ("lock_in", "Lock-in period", 2, r"lock[- ]?in", "You may have to pay for the full period even if you leave.", "Indian Contract Act 1872, s.74: the amount must be a reasonable estimate of loss.", "Limit it to a short period, or to one or two months' rent as an exit fee. Make it bind both sides."),
    ("deposit_forfeit", "Deposit can be kept or deducted freely", 3, r"(forfeit\w*|non[- ]?refundable).{0,80}deposit|deposit.{0,120}(forfeit\w*|non[- ]?refundable|sole discretion)", "You could lose the deposit without a fair reason.", "Model Tenancy Act 2021, s.11 where adopted; Indian Contract Act 1872, s.74.", "Allow deductions only for unpaid dues and proven damage beyond normal wear, with bills, and refund on handover."),
    ("auto_renew", "Renews automatically", 2, r"auto(matic(ally)?)?[- ]?renew|renew\w* automatically|deemed (to be )?renewed", "You keep paying unless you cancel in time.", "", "Ask for renewal only with your written consent, or a reminder 30 days before."),
    ("unilateral_change", "They can change the terms alone", 3, r"(reserves? the right|may|entitled) to (modify|change|amend|revise|alter).{0,100}(without (prior )?notice|sole discretion|any time)|(modify|change|amend|revise).{0,80}without (prior )?notice", "The deal you sign may not be the deal you get.", "Consumer Protection Act 2019, s.2(46)", "Changes only in writing, signed by both."),
    ("rent_hike", "Large or open-ended rent increase", 2, r"rent.{0,80}(increase|enhance|escalat|revis)\w*.{0,80}(1[1-9]|[2-9]\d) ?%|rent.{0,60}(increase|revise)\w*.{0,40}(discretion|as decided)", "Your rent may rise sharply.", "Model Tenancy Act 2021, s.9 where adopted: revision as agreed, or with 3 months' written notice.", "Fix the increase, for example 5% every 11 months."),
    ("entry", "Owner can enter at any time", 2, r"(landlord|lessor|owner|licensor).{0,80}(enter|inspect|access).{0,60}(any time|without (prior )?notice)", "You lose your privacy at home.", "Model Tenancy Act 2021, s.17 where adopted: 24 hours' written notice.", "Entry only with 24 hours' notice, between 7 am and 8 pm."),
    ("ip_all", "All your ideas and work belong to them", 2, r"(all|any) (intellectual property|inventions?|works?|ideas).{0,160}(vest|belong|assign|property of|owned by)", "It may even cover things you make in your own time.", "Copyright Act 1957, s.17 to s.19: an assignment should state the work, rights, period and place.", "Limit it to work made for this contract, and transfer it only after full payment."),
    ("late_pay", "Payment is delayed or conditional", 3, r"payment.{0,100}(upon|subject to|after).{0,40}(satisfaction|receipt of payment from|client'?s? payment|sole discretion)|(60|75|90|120) days (of|from|after).{0,30}(invoice|receipt)", "You may finish the work and still wait, or never be paid.", "MSMED Act 2006, s.15: registered micro and small suppliers must be paid within 45 days at most.", "Ask for an advance, milestones and payment within 15 to 30 days, with interest after that."),
    ("penalty", "Heavy penalty or interest", 2, r"penal(ty|ties)|(interest|charges).{0,40}(\d{2,}) ?% ?(per month|p\.?m|monthly)|(2[4-9]|[3-9]\d) ?% ?(per annum|p\.?a)", "Small delays can become large debts.", "Indian Contract Act 1872, s.74", "Cap it, and add a grace period."),
    ("far_court", "Disputes only in a place they choose", 1, r"(exclusive|sole) jurisdiction|courts? (at|in|of) [A-Z][a-z]+ (alone|only|shall have)", "You may have to travel far to enforce your rights.", "Consumers can still file where they live: Consumer Protection Act 2019, s.34.", "Ask for the courts of your own city."),
    ("arbitration", "Private arbitration chosen by them", 2, r"arbitrat\w+.{0,200}(appointed|nominated|chosen) by the (company|lender|landlord|lessor|employer|first party)|sole arbitrator.{0,60}appointed by", "The other side picks the judge.", "Arbitration and Conciliation Act 1996, s.12(5): one side generally cannot appoint its own arbitrator alone.", "Appoint the arbitrator together, or through the High Court."),
    ("notice_long", "Long notice period", 1, r"notice period.{0,60}(90|120|180) days|(three|six|3|6) months'? (prior )?(written )?notice", "Leaving may take months.", "", "Ask for 30 days, or the option to pay for the remaining notice."),
    ("salary_hold", "Pay or documents can be withheld", 3, r"(withhold|forfeit)\w*.{0,60}(salary|wages|dues|certificates?|documents)|original (certificates?|documents).{0,60}(submit|deposit|retain)", "Your pay or certificates could be used as pressure.", "Code on Wages 2019, s.17 and s.18: wages must be paid on time and only listed deductions are allowed.", "Delete it. Never hand over original certificates."),
    ("data", "Broad use of your personal data", 2, r"(share|disclose|transfer)\w*.{0,80}(personal (data|information)).{0,80}(third part|affiliat|partners)", "Your details may be passed around.", "Digital Personal Data Protection Act 2023 (main duties apply from May 2027)", "Limit use to this contract, with your consent for anything else."),
    ("as_is", "No responsibility for defects", 2, r"\bas[- ]is\b|no (warrant(y|ies)|liability).{0,60}(whatsoever|of any kind)|not (be )?(liable|responsible) for any", "They try to avoid responsibility if something goes wrong.", "Consumer Protection Act 2019, s.84 to s.87: product liability cannot simply be waived.", "Ask for a clear warranty period and a remedy."),
)

TYPES = {
    "rental": ("Rent agreement", r"\b(tenant|landlord|lessor|lessee|licensee|licensor|monthly rent|premises)\b"),
    "employment": ("Employment contract", r"\b(employee|employer|employment|probation|ctc|salary|designation)\b"),
    "loan": ("Loan agreement", r"\b(borrower|lender|emi|loan amount|repayment|principal)\b"),
    "freelance": ("Freelance or service contract", r"\b(freelancer|contractor|consultant|client|deliverables?|scope of work|service provider|milestone)\b"),
    "nda": ("Confidentiality agreement (NDA)", r"\b(confidential information|disclosing party|receiving party|non-disclosure)\b"),
    "founder": ("Founder or investment agreement", r"\b(founders?|co-founder|shareholders?|equity|vesting|investor|term sheet|cap table)\b"),
    "terms": ("Terms or policy", r"\b(terms of (use|service)|privacy policy|refund policy|website|app users?)\b"),
}

MUST_HAVE = {
    "rental": (("Deposit amount and refund date", r"deposit.{0,200}(refund|return)"), ("Notice period for both sides", r"notice"), ("Who pays for repairs", r"repair|maintenance"), ("Rent amount and due date", r"rent.{0,120}(on or before|due|every month|payable|day of)"), ("List of fittings and condition", r"inventory|fittings|annexure|condition of")),
    "employment": (("Salary and pay date", r"salary|ctc|remuneration"), ("Working hours and leave", r"leave|working hours"), ("Notice period", r"notice"), ("Final settlement on leaving", r"full and final|settlement|final wages")),
    "loan": (("Interest rate and total cost", r"interest|annual percentage|apr"), ("Repayment schedule", r"schedule|emi|instal"), ("Early repayment terms", r"prepay|foreclos|pre-?clos"), ("Grievance contact", r"grievance|ombudsman")),
    "freelance": (("Scope of work", r"scope|deliverable"), ("Payment dates and late interest", r"interest|within \d+ days"), ("Advance payment", r"advance|upfront|deposit"), ("When ownership transfers", r"intellectual property|copyright|ownership"), ("Kill fee if cancelled", r"cancel|kill fee|terminat"), ("Limit on number of revisions", r"revision")),
    "nda": (("What is not confidential", r"public(ly)? (domain|available|known)|exception|exclu"), ("End date", r"\d+ (years?|months?)|(two|three|five) \(?\d?\)? ?years"), ("Return of information", r"return|destroy")),
    "founder": (("Vesting schedule", r"vest"), ("IP assigned to the company", r"intellectual property|assign"), ("What happens if a founder leaves", r"leaver|leav|exit|resign"), ("Who decides what", r"board|reserved matters|voting|decision"), ("Dispute resolution", r"arbitrat|dispute|jurisdiction")),
    "terms": (("Grievance officer", r"grievance"), ("Refund or cancellation terms", r"refund|cancel"), ("How your data is used", r"privacy|personal (data|information)")),
}


def _sentences(text: str) -> list[str]:
    """PDF lines wrap mid-sentence, so only blank lines and full stops end a clause."""
    joined = re.sub(r"[ \t]*\n(?!\s*\n)[ \t]*", " ", text)
    return [s for s in split_sentences(joined) if len(s) > 3]


def guess_type(text: str) -> str:
    counts = {k: len(re.findall(p, text, re.I)) for k, (_, p) in TYPES.items()}
    best = max(counts, key=lambda k: counts[k])
    return best if counts[best] else "terms"


def analyse(text: str, doc_type: str = "auto", language: str = "en") -> dict:
    kind = doc_type if doc_type in TYPES else guess_type(text)
    flat = text.replace("\r", "")
    sentences = _sentences(flat)
    findings = []
    for cid, title, severity, pattern, why, law, asks in CLAUSES:
        if sentence := next((s for s in sentences if re.search(pattern, s, re.I)), None):
            findings.append({"id": cid, "title": title, "severity": severity, "quote": sentence[:500], "why": why, "law": law, "ask": asks, "source": "rules"})
    missing = [label for label, pattern in MUST_HAVE[kind] if not re.search(pattern, flat, re.I | re.S)]
    summary, method = "", "rules"
    try:
        reply = ai.ask_json(
            f"Explain this {TYPES[kind][0].lower()} to the weaker party (tenant, employee, borrower, freelancer or customer). "
            f'Write summary, title, why and ask in {ai.LANGUAGES.get(language, "English")}. JSON: {{"summary": "3-5 short sentences on what they are agreeing to", '
            '"risks": [{"quote": "exact words copied from the document, under 40 words", "title": "", "why": "", "ask": "", "severity": 1-3}]}. At most 6 risks. Only real problems.', flat[:24000], max_tokens=2600)
        summary = ai.clean(reply.get("summary"), 1200)
        method = "rules+ai"
        squeezed = re.sub(r"\W+", "", flat).lower()
        for r in (reply.get("risks") or [])[:6]:
            quote = ai.clean(r.get("quote"), 400) if isinstance(r, dict) else ""
            core = re.sub(r"\W+", "", quote).lower()
            if len(core) < 12 or core not in squeezed:
                continue  # the quote is not in the document, so do not show it
            if any(core[:40] in re.sub(r"\W+", "", f["quote"]).lower() for f in findings):
                continue
            sev = r.get("severity")
            findings.append({"id": "ai", "title": ai.clean(r.get("title"), 120) or "Check this clause", "severity": sev if sev in (1, 2, 3) else 2, "quote": quote,
                             "why": ai.clean(r.get("why"), 400), "law": "", "ask": ai.clean(r.get("ask"), 400), "source": "ai"})
    except ai.AIUnavailable:
        pass
    findings.sort(key=lambda f: -f["severity"])
    risk = min(100, sum({1: 6, 2: 13, 3: 24}[f["severity"]] for f in findings) + 5 * len(missing))
    amounts = list(dict.fromkeys(find_amounts(flat)))[:8]
    level = "high" if risk >= 60 else "medium" if risk >= 25 else "low"
    if not summary:
        serious = sum(f["severity"] == 3 for f in findings)
        summary = (f"This looks like a {TYPES[kind][0].lower()}. We found {len(findings)} clause{'s' * (len(findings) != 1)} worth questioning"
                   + (f", {serious} of them serious" if serious else "") + (f", and {len(missing)} usual protection{'s' * (len(missing) != 1)} that we could not find." if missing else "."))
    return {"type": kind, "type_label": TYPES[kind][0], "risk": risk, "level": level, "summary": summary, "findings": findings, "missing": missing,
            "dates": for_document("\n".join(sentences)), "amounts": amounts, "method": method, "message": _message(kind, findings, missing)}


def _message(kind: str, findings: list[dict], missing: list[str]) -> str:
    if not findings and not missing:
        return ""
    rows = [f"{i}. {f['title']}: {f['ask']}" for i, f in enumerate([f for f in findings if f["ask"]][:6], 1)]
    if missing:
        rows.append(f"{len(rows) + 1}. Please also add: {'; '.join(m[0].lower() + m[1:] for m in missing)}.")
    return f"Hello,\n\nThank you for sending the {TYPES[kind][0]}. Before I sign, I would like to discuss these points:\n\n" + "\n".join(rows) + "\n\nPlease share a revised draft. Thank you."
