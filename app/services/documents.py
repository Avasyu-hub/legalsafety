"""Draft documents from case facts. Templates are fixed; AI may only polish the statement of facts."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from app.services import ai
from app.services.kb import CATEGORIES, ans, parse_iso
from app.services.textparse import find_amounts, inr, nice, split_sentences


@dataclass(frozen=True)
class DocType:
    title: str
    about: str
    to_role: str


TYPES = {
    "legal_notice": DocType("Demand notice", "A formal first step that gives the other side a clear date to put things right.", "The other side"),
    "consumer_complaint": DocType("Consumer complaint", "For the District Consumer Commission, ready to file on e-Jagriti.", "The company or seller"),
    "police_complaint": DocType("Police complaint (FIR draft)", "A written complaint to hand in at the police station or attach to the cybercrime portal.", "The accused (write 'Unknown' if you do not know)"),
    "bank_letter": DocType("Letter to your bank", "Reports a disputed payment and starts the bank's 30-day clock.", "Your bank or payment app"),
    "labour_complaint": DocType("Labour office complaint", "For conciliation or a claim for unpaid wages.", "Your employer"),
    "posh_complaint": DocType("Internal Committee complaint", "A complaint under the POSH Act, 2013.", "The person you are complaining about"),
    "rti_application": DocType("RTI application", "Asks a public office for information and records.", "The public office"),
    "evidence_certificate": DocType("Electronic evidence certificate (draft)", "Draft certificate under s.63(4) of the Bharatiya Sakshya Adhiniyam for your digital files.", "The court or authority"),
}


def available(facts: dict) -> list[str]:
    kinds = list(CATEGORIES[facts["category"]].documents)
    if facts["category"] == "other":
        kinds.append("rti_application")
    return [*kinds, "evidence_certificate"]


def _narrative(facts: dict, story: str) -> list[str]:
    """Numbered facts. AI rewording is rejected if it introduces any figure the user never gave."""
    rows = [f"On {nice(d)}, {e['text']}" if (d := parse_iso(e.get("date"))) and not re.search(r"\d{4}|\bago\b|yesterday|\blast\b", e["text"]) else e["text"]
            for e in facts.get("events") or []]
    plain = rows if len(rows) >= 2 else split_sentences(story)
    try:
        reply = ai.ask_json('Rewrite this account as numbered facts for a formal legal document, in English, first person ("I"). One fact per item, in date order, '
                            'at most 12 items, no legal argument, no adjectives, nothing added. JSON: {"facts": ["..."]}', story)
        items = [t for i in reply.get("facts") or [] if (t := ai.clean(i, 500))][:12]
        known = set(find_amounts(story)) | {facts.get("amount")}
        digits = set(re.findall(r"\d+", story.translate(str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯", "01234567890123456789"))))
        joined = " ".join(items)
        if items and set(find_amounts(joined)) <= known and all(n in digits or len(n) < 3 or n in str(facts.get("incident_date")) for n in re.findall(r"\d+", joined.replace(",", ""))):
            return items
    except ai.AIUnavailable:
        pass
    return [s if s.endswith((".", "।", "!", "?")) else s + "." for s in plain[:15]]


_DEMAND = {
    "tenancy": ("return of my security deposit", "You are bound to return the refundable deposit after only fair and proven deductions. No lawful deduction has been explained to me with bills. Withholding it is a breach of our tenancy terms and of the Indian Contract Act, 1872, and of the tenancy law in force in the state."),
    "employment": ("payment of my unpaid wages and dues", "Under section 17 of the Code on Wages, 2019, wages must be paid on time, and all wages due must be paid within two working days of a person leaving employment. Under section 45, the authority may award the amount due together with compensation of up to ten times the claim."),
    "consumer": ("refund and compensation for defective goods or deficient service", "Your conduct amounts to a defect in goods, deficiency in service and/or an unfair trade practice under sections 2(10), 2(11) and 2(47) of the Consumer Protection Act, 2019. I am entitled to relief under section 39 of that Act."),
    "money_recovery": ("payment of the amount owed to me", "Your failure to pay is a breach of our agreement. I am entitled to recover the amount with interest and damages under section 73 of the Indian Contract Act, 1872."),
    "property": ("performance of your obligations about the property", "Your acts are in breach of our agreement and of my legal rights in the property. I reserve my right to claim possession, specific performance, refund with interest and damages, including under the Real Estate (Regulation and Development) Act, 2016 where it applies."),
    "cheque_bounce": ("payment of a dishonoured cheque under section 138 of the Negotiable Instruments Act, 1881", "The cheque was issued to discharge a legally enforceable debt and was returned unpaid. Unless the cheque amount is paid within 15 days of receiving this notice, an offence under section 138 of the Negotiable Instruments Act, 1881 will be complete, and I will file a complaint before the competent Magistrate."),
    "other": ("resolution of my grievance", "Your acts have caused me loss and inconvenience, for which I hold you responsible."),
}

GAP = "[Fill in: {}]"


def _gap(value, label: str) -> str:
    return str(value).strip() if value and str(value).strip() else GAP.format(label)


def draft(kind: str, facts: dict, story: str, evidence: list, details: dict) -> tuple[str, str]:
    """Returns (title, body). Anything unknown is left as a visible [Fill in: ...] gap."""
    d = {k: str(v or "").strip() for k, v in details.items()}
    me = _gap(d.get("sender_name") or facts.get("claimant"), "your full name")
    my_address = _gap(d.get("sender_address"), "your full address")
    my_contact = _gap(d.get("sender_contact"), "your phone and email")
    them = _gap(d.get("recipient_name") or facts.get("respondent"), "name of the other side")
    their_address = _gap(d.get("recipient_address"), "their full address")
    place = facts.get("city") or facts.get("state") or GAP.format("place")
    amount = inr(facts["amount"]) if facts.get("amount") else GAP.format("amount")
    today = nice(date.today())
    days = max(7, min(60, int(d["days"]) if d.get("days", "").isdigit() else 15))
    category = facts["category"]
    if kind == "evidence_certificate":
        return TYPES[kind].title, _certificate(me, my_address, place, today, evidence)

    points = _narrative(facts, story)
    numbered = "\n".join(f"{i}. {p}" for i, p in enumerate(points, 1))
    n = len(points)
    annex = "\n".join(f"Annexure {i}: {e.filename}" + (f" ({e.note})" if e.note else "") for i, e in enumerate(evidence, 1)) or "[List the copies you attach]"
    sign = f"\n\nPlace: {place}\nDate: {today}\n\n\n______________________\n{me}\n{my_contact}"
    title = TYPES[kind].title

    if kind == "legal_notice":
        subject, law = _DEMAND.get(category, _DEMAND["other"])
        cheque = ""
        if category == "cheque_bounce":
            days = 15  # fixed by s.138
            memo = parse_iso(ans(facts, "memo_date"))
            cheque = (f"\n{n + 1}. Cheque No. [Fill in: number] dated [Fill in: date] for {amount}, drawn on [Fill in: bank and branch], was returned unpaid by a memo dated "
                      f"{nice(memo) if memo else GAP.format('memo date')} with the reason \"[Fill in: reason on memo]\".")
            n += 1
        demand = f"pay me {amount}" if facts.get("amount") or category in _DEMAND and category not in ("property", "other") else "[Fill in: exactly what you want them to do]"
        body = f"""DEMAND NOTICE
By Speed Post with acknowledgement, and by email

Date: {today}

To,
{them}
{their_address}

From,
{me}
{my_address}
{my_contact}

Subject: Notice for {subject}

Sir/Madam,

I state as follows:

{numbered}{cheque}
{n + 1}. {law}

DEMAND

I call upon you to {demand} within {days} days of receiving this notice.

If you do not comply, I will start legal proceedings before the appropriate forum, at your risk as to costs and consequences, without further notice to you. I remain open to a fair written settlement within this period.

This notice is without prejudice to my other rights and remedies. I have kept a copy.{sign}"""
    elif kind == "consumer_complaint":
        value = facts.get("amount") or 0
        level, seat = ("NATIONAL", "New Delhi") if value > 20_000_000 else ("STATE", facts.get("state") or place) if value > 5_000_000 else ("DISTRICT", place)
        section = {"DISTRICT": "35", "STATE": "47", "NATIONAL": "58"}[level]
        body = f"""BEFORE THE {level} CONSUMER DISPUTES REDRESSAL COMMISSION, {seat.upper()}
Consumer Complaint No. ________ of {date.today().year}
(Complaint under section {section} of the Consumer Protection Act, 2019)

{me}
{my_address}
... Complainant

Versus

{them}
{their_address}
... Opposite Party

THE COMPLAINANT STATES:

FACTS

{numbered}

LEGAL GROUNDS

{n + 1}. I am a consumer under section 2(7) of the Act. I paid {amount} for personal use and not for resale or any commercial purpose.
{n + 2}. The acts of the Opposite Party amount to a defect in goods and/or deficiency in service and/or an unfair trade practice under sections 2(10), 2(11) and 2(47).

JURISDICTION AND LIMITATION

{n + 3}. I live or work within the area of this Commission, and the amount paid is within its pecuniary limits.
{n + 4}. The cause of action arose on or about {nice(day) if (day := parse_iso(facts.get('incident_date'))) else GAP.format('date')}. This complaint is within the two years allowed by section 69.

RELIEF SOUGHT

(a) Refund of {amount} with interest from the date of payment, or replacement or repair free of cost;
(b) Compensation of [Fill in: amount] for harassment and loss;
(c) Costs of this complaint of [Fill in: amount];
(d) Any other relief the Commission finds fit.

DOCUMENTS

{annex}

VERIFICATION

I, {me}, verify that the contents of this complaint are true to my knowledge and belief and that nothing material has been hidden. I have not filed any other complaint on the same subject before any other court or commission.{sign}

Note: attach a signed affidavit in support, as the Commission requires."""
    elif kind == "police_complaint":
        offences = {"online_fraud": "cheating (BNS s.318(4)), cheating by personation (BNS s.319(2)) and sections 66C and 66D of the Information Technology Act, 2000",
                    "harassment": "criminal intimidation (BNS s.351), stalking (BNS s.78) and extortion (BNS s.308), as the facts may show",
                    "workplace_harassment": "sexual harassment (BNS s.75), assault to outrage modesty (BNS s.74), stalking (BNS s.78) and insulting modesty (BNS s.79), as the facts may show",
                    "domestic_violence": "cruelty (BNS s.85), voluntarily causing hurt (BNS s.115(2)) and criminal intimidation (BNS s.351), as the facts may show",
                    "tenancy": "criminal trespass (BNS s.329) and criminal intimidation (BNS s.351), as the facts may show"}.get(category, "the offences that the facts disclose")
        money = f"\n\nAmount lost: {amount}\nTransaction ID (UTR): [Fill in]\nMy bank and account ending: [Fill in]\nReceiving UPI ID, account or phone: [Fill in]\n\nPlease alert the banks concerned at once so that the money can be held." if category == "online_fraud" else ""
        body = f"""To,
The Station House Officer
[Fill in: police station]

Subject: Complaint for registration of an FIR under section 173 of the Bharatiya Nagarik Suraksha Sanhita, 2023

Sir/Madam,

I, {me}, residing at {my_address}, wish to report the following.

Accused: {them}
Details known: {their_address if d.get('recipient_address') else '[Fill in: phone, UPI ID, profile link or address, or write Unknown]'}

WHAT HAPPENED

{numbered}{money}

These facts appear to disclose {offences}. Please apply the correct sections.

If the place of the incident is outside your area, please register a Zero FIR and transfer it, as section 173(1) allows. Please give me a copy of the FIR free of cost under section 173(2).

I attach copies of:
{annex}

The above is true to the best of my knowledge.{sign}"""
    elif kind == "bank_letter":
        body = f"""To,
The Nodal / Grievance Officer
{_gap(d.get('recipient_name'), 'name of your bank or payment app')}
{their_address if d.get('recipient_address') else '[Fill in: branch or email address]'}

Date: {today}

Subject: Disputed transaction of {amount}: request to block, investigate and reverse

Sir/Madam,

Account holder: {me}
Account or UPI ID: [Fill in: last 4 digits or UPI ID]
Transaction ID (UTR): [Fill in]
Date of transaction: {nice(day) if (day := parse_iso(facts.get('incident_date'))) else GAP.format('date')}
Amount: {amount}

What happened:

{numbered}

I request you to:
(a) block the affected card, account or UPI handle;
(b) contact the receiving bank at once to hold the money;
(c) credit the disputed amount while you investigate, where the RBI rules on unauthorised electronic transactions apply;
(d) give me a complaint number and a written reply.

If I do not receive a satisfactory reply within 30 days, I will approach the RBI Ombudsman under the Reserve Bank - Integrated Ombudsman Scheme, 2026.

Cybercrime complaint number: [Fill in if you have one]{sign}"""
    elif kind == "labour_complaint":
        body = f"""To,
The Labour Commissioner / Authority under the Code on Wages, 2019
{place}

Subject: Complaint about unpaid wages and dues against {them}

Sir/Madam,

Worker: {me}, {my_address}
Employer: {them}, {their_address}
Post held: [Fill in]
Employed from: [Fill in] to [Fill in, or 'still employed']
Monthly wage: [Fill in]

FACTS

{numbered}

AMOUNT DUE

Total claimed: {amount}
[Fill in: month-wise break-up of wages, leave encashment, overtime and deductions]

I request you to call the employer, direct payment of the amount due, and award compensation under section 45 of the Code on Wages, 2019. I also request action for breach of the time limits in section 17.

DOCUMENTS

{annex}

The above is true to my knowledge.{sign}"""
    elif kind == "posh_complaint":
        body = f"""CONFIDENTIAL

To,
The Presiding Officer
Internal Committee, [Fill in: name of organisation]
(or the Local Committee of the district)

Date: {today}

Subject: Complaint under section 9 of the Sexual Harassment of Women at Workplace (Prevention, Prohibition and Redressal) Act, 2013

Madam,

Complainant: {me}, [Fill in: role and department]
Respondent: {them}, [Fill in: role and department]

INCIDENTS

{numbered}

I request the Committee to:
(a) hold an inquiry and complete it within 90 days as section 11 requires;
(b) grant interim relief under section 12 while the inquiry is pending: [Fill in: transfer, leave, or change of reporting line];
(c) keep my identity and this complaint confidential under section 16;
(d) make sure I face no retaliation.

Witnesses: [Fill in names, or 'None']

DOCUMENTS

{annex}{sign}"""
    else:
        body = f"""APPLICATION UNDER SECTION 6 OF THE RIGHT TO INFORMATION ACT, 2005

To,
The Public Information Officer
{them}
{their_address}

Date: {today}

Applicant: {me}
Address: {my_address}
Contact: {my_contact}

Please provide the following information:

1. [Fill in: a specific record, for example 'daily progress of my application no. ___ dated ___']
2. Names and designations of the officers with whom it has been pending, with dates.
3. Copies of the file notings and rules that apply.

Period: [Fill in]

Background: {facts.get('summary') or '[Fill in]'}

I am a citizen of India. I enclose the fee of ₹10 [or: I am exempt as a Below Poverty Line card holder; copy attached]. If this information is held by another office, please transfer this application under section 6(3) and inform me.{sign}"""
    return title, body


_JOINT_DEMAND = {
    "tenancy": ("return of our security deposits and other dues", "Each of us paid you a refundable deposit or is owed dues under our tenancy. Withholding them without proven, lawful deductions is a breach of the tenancy terms and of the Indian Contract Act, 1872, and of the tenancy law in force in the state."),
    "money_recovery": ("payment of the amounts you owe us", "Your failure to pay each of us is a breach of our agreements. We are entitled to recover the amounts with interest and damages under section 73 of the Indian Contract Act, 1872."),
    "property": ("performance of your obligations to us", "Your acts are in breach of our agreements. We reserve our rights to possession, refund with interest and damages, including under the Real Estate (Regulation and Development) Act, 2016 where it applies."),
    "other": ("resolution of our grievances", "Your acts have caused loss to each of us, for which we hold you responsible."),
}


def joint(category: str, facts: dict, people: list[dict]) -> tuple[str, str]:
    """One paper for several people who agreed to share their details. Each person signs for their own facts."""
    them, place, today = _gap(facts.get("respondent"), "name of the other side"), GAP.format("place"), nice(date.today())
    amounts = [p.get("amount") or 0 for p in people]
    total = inr(sum(amounts)) if any(amounts) else GAP.format("total amount")
    when = {p["name"]: parse_iso(p.get("date")) for p in people}

    def person(i: int, p: dict) -> str:
        lines = [f"{i}. {p['name']}" + (f", {p['place']}" if p.get("place") else ""), f"   Contact: {p['contact']}", f"   Address: {GAP.format('full address of ' + p['name'])}"]
        lines += [f"   Amount: {inr(p['amount'])}"] if p.get("amount") else []
        return "\n".join(lines)

    who = "\n\n".join(person(i, p) for i, p in enumerate(people, 1))
    accounts = "\n\n".join(f"{i}. {p['name']}" + (f" ({nice(d)})" if (d := parse_iso(p.get("date"))) else "") + f"\n{p['text']}" for i, p in enumerate(people, 1))
    dated = sorted((d, name) for name, d in when.items() if d)
    timeline = "\n".join(f"{nice(d)}: {name}" for d, name in dated) if len(dated) > 1 else ""
    proof = "\n".join(f"{p['name']}: {', '.join(p['files']) if p.get('files') else '[List the copies you attach]'}" for p in people)
    sign = f"\n\nPlace: {place}\nDate: {today}\n" + "".join(f"\n\n______________________\n{p['name']}" for p in people)
    facts_part = f"THE PEOPLE\n\n{who}\n\nWHAT HAPPENED TO EACH OF US\n\n{accounts}" + (f"\n\nTHE PATTERN, IN DATE ORDER\n\n{timeline}" if timeline else "")
    own = "Each of us confirms only the facts stated under our own name, which are true to our knowledge and belief."

    if category == "consumer":
        return "Joint consumer complaint", f"""BEFORE THE [Fill in: DISTRICT or STATE] CONSUMER DISPUTES REDRESSAL COMMISSION, {place}
Consumer Complaint No. ________ of {date.today().year}
(Joint complaint under section 35(1)(a) of the Consumer Protection Act, 2019)

{chr(10).join(f"{i}. {p['name']}" for i, p in enumerate(people, 1))}
... Complainants

Versus

{them}
[Fill in: their full address]
... Opposite Party

{facts_part}

WHY WE COMPLAIN TOGETHER

We have the same grievance against the same Opposite Party. In Brigade Enterprises Ltd. v. Anil Kumar Virmani (17 December 2021), the Supreme Court held that consumers with a common grievance may join in one complaint, and need not file it in a representative capacity under section 35(1)(c). We complain only for ourselves.

LEGAL GROUNDS

Each of us is a consumer under section 2(7). The acts of the Opposite Party amount to a defect in goods and/or deficiency in service and/or an unfair trade practice under sections 2(10), 2(11) and 2(47). Each complaint is within the two years allowed by section 69. [Correct this if it is not so for anyone.]

RELIEF SOUGHT

(a) Refund to each complainant of the amount shown against their name, {total} in all, with interest;
(b) Compensation of [Fill in: amount] to each complainant;
(c) Costs of this complaint;
(d) Any other relief the Commission finds fit.

DOCUMENTS

{proof}

VERIFICATION

{own} None of us has filed another complaint on the same subject.{sign}

Before you file: every complainant signs and gives an affidavit. Ask the Commission or an advocate whether your payments are added together to decide between the District and State Commission."""
    if category == "employment":
        return "Joint wage claim", f"""To,
The Authority under section 45 of the Code on Wages, 2019
{place}

Subject: Single application for several employees of {them}, under section 45(5) of the Code on Wages, 2019

Sir/Madam,

We are or were employed in the same establishment:

Employer: {them}
Establishment and address: [Fill in]

{facts_part}

AMOUNT DUE

Total claimed for all of us: {total}
[Fill in: month-wise break-up for each person]

Section 45(5) allows a single application for any number of employees of an establishment. We request you to call the employer, direct payment of each person's dues, and award compensation under section 45.

DOCUMENTS

{proof}

{own}{sign}

Before you file: ask the labour office for the form your state uses for a group claim."""
    if category == "online_fraud":
        return "Joint police complaint", f"""To,
The Officer in Charge
Cyber Crime Police Station, {place}

Subject: Several people cheated by the same person or group: request for registration of an FIR under section 173 of the Bharatiya Nagarik Suraksha Sanhita, 2023

Sir/Madam,

We were cheated separately and later found that the same details were used against each of us.

Accused: {them}
Phone, UPI ID, account or GST number used against all of us: [Fill in]

{facts_part}

Total lost by all of us: {total}

Transaction IDs (UTR) and cybercrime complaint numbers:
{chr(10).join(f"{p['name']}: [Fill in]" for p in people)}

These facts appear to disclose cheating (BNS s.318(4)), cheating by personation (BNS s.319(2)), criminal conspiracy (BNS s.61) and offences under sections 66C and 66D of the Information Technology Act, 2000. Please apply the correct sections.

In State (NCT of Delhi) v. Khimji Bhai Jadeja, 2026 INSC 25, the Supreme Court held that a single FIR may be registered where one conspiracy cheated many people. We request that our complaints be looked at together, and that the banks concerned be alerted so that any money left can be held.

We attach copies of:
{proof}

{own}{sign}

Important: this does not replace your own report. Each person should also call 1930 and file at cybercrime.gov.in, so that the bank can act on their own transaction."""
    subject, law = _JOINT_DEMAND.get(category, _JOINT_DEMAND["other"])
    cheque = "\n\nImportant: for a bounced cheque, each person must also send their own notice under section 138 of the Negotiable Instruments Act, 1881 within 30 days of the bank's memo. This joint notice does not replace it." if category == "cheque_bounce" else ""
    return "Joint demand notice", f"""JOINT DEMAND NOTICE
By Speed Post with acknowledgement, and by email

Date: {today}

To,
{them}
[Fill in: their full address]

Subject: Notice for {subject}

Sir/Madam,

We write together because each of us has the same problem with you.

{facts_part}

{law}

DEMAND

We call upon you to settle with each of us, {total} in all, within 15 days of receiving this notice.

If you do not, each of us will start legal proceedings before the appropriate forum, and will support the others with evidence, at your risk as to costs and consequences. We remain open to a fair written settlement within this period.

{own} This notice is without prejudice to the other rights of each of us.{sign}{cheque}"""


def _certificate(me: str, address: str, place: str, today: str, evidence: list) -> str:
    rows = "\n".join(f"{i}. {e.filename}\n   SHA-256: {e.sha256}" for i, e in enumerate(evidence, 1)) or "[Upload your files first, so their hash values appear here]"
    return f"""CERTIFICATE UNDER SECTION 63(4) OF THE BHARATIYA SAKSHYA ADHINIYAM, 2023
PART A (to be filled by the party)

I, {me}, residing at {address}, do solemnly affirm and state as follows:

1. I am producing the electronic records listed below, which came from the following device or source: [Fill in: for example, my mobile phone, make, model, serial number or IMEI].

2. The device was in my lawful control and was used regularly to create, store or process such information. [Correct this if it is not so.]

3. During that period the device was working properly or, if not, any fault did not affect the electronic record or its accuracy.

4. The hash values of the records, calculated with the SHA-256 algorithm, are:

{rows}

5. This is stated to the best of my knowledge and belief.

Place: {place}
Date: {today}


______________________
{me}

PART B (to be filled by an expert)

Part B must be completed and signed by a person with technical knowledge, who confirms the hash values. Ask your advocate who should sign it. Keep the original phone or device, unedited."""


def gaps(body: str) -> list[str]:
    seen: list[str] = []
    for m in re.finditer(r"\[(?:Fill in[^\]]*|List[^\]]*|Upload[^\]]*)\]", body):
        if m[0] not in seen:
            seen.append(m[0])
    return seen
