"""Legal knowledge base for India. Plain data plus small, testable conditions.

Reviewed December 2026. Statutes used here: Bharatiya Nyaya Sanhita 2023 (BNS), Bharatiya Nagarik
Suraksha Sanhita 2023 (BNSS), Bharatiya Sakshya Adhiniyam 2023 (BSA), Consumer Protection Act 2019,
the four Labour Codes (in force from 21 November 2025), Model Tenancy Act 2021 (applies only where a
state has adopted it) and the RBI Integrated Ombudsman Scheme 2026.

Have a practising advocate review this file before launch and whenever the law changes.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

REVIEWED_ON = "December 2026"

APPLIES, DEPENDS, LIMIT = "applies", "depends", "limit"
Facts = dict


@dataclass(frozen=True)
class Question:
    id: str
    text: str
    why: str
    type: str = "choice"  # choice | text | date | money
    options: tuple[str, ...] = ("Yes", "No", "Not sure")


@dataclass(frozen=True)
class Right:
    title: str
    law: str
    text: str
    status: str | Callable[[Facts], str | None] = APPLIES


@dataclass(frozen=True)
class Proof:
    kind: str
    label: str
    weight: int = 1


@dataclass(frozen=True)
class Claim:
    id: str
    text: str
    proofs: tuple[Proof, ...]


@dataclass(frozen=True)
class StepT:
    title: str
    detail: str
    duration: str = ""
    link: str = ""
    action: str = ""


@dataclass(frozen=True)
class Forum:
    id: str
    name: str
    about: str
    cost: int       # each 1-5, where 5 is best for the user
    speed: int
    ease: int
    power: int      # how far this forum can force an outcome
    cost_note: str
    time_note: str
    steps: tuple[StepT, ...]
    link: str = ""
    fits: Callable[[Facts], tuple[int, str] | None] | None = None  # (score adjustment, reason); None hides it


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    icon: str
    blurb: str
    keywords: dict[str, int]
    questions: tuple[Question, ...]
    rights: tuple[Right, ...]
    claims: tuple[Claim, ...]
    forums: tuple[Forum, ...]
    documents: tuple[str, ...]
    sensitive: bool = False
    rules: tuple = field(default_factory=tuple)  # deadline rules, see deadlines.py


# --- small helpers over facts ------------------------------------------------------------------

def ans(f: Facts, key: str) -> str:
    return str((f.get("answers") or {}).get(key) or "").strip()


def yes(f: Facts, key: str) -> bool:
    return ans(f, key).lower().startswith("yes")


def no(f: Facts, key: str) -> bool:
    return ans(f, key).lower().startswith("no") and not ans(f, key).lower().startswith("not")


def amount(f: Facts) -> float | None:
    return f.get("amount")


def by_answer(key: str, when_yes: str = APPLIES, when_no: str | None = LIMIT, unknown: str = DEPENDS):
    def check(f: Facts):
        return when_yes if yes(f, key) else when_no if no(f, key) else unknown
    return check


def within_years(years: int):
    def check(f: Facts):
        day = parse_iso(f.get("incident_date"))
        if day is None:
            return DEPENDS
        return APPLIES if (date.today() - day).days <= years * 365 else LIMIT
    return check


def parse_iso(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


# --- reusable proofs, steps and forums ----------------------------------------------------------

P_PAY = Proof("payment", "Payment proof (UPI or bank statement, receipt)", 3)
P_CHAT = Proof("chat", "Messages or emails with the other side", 2)
P_ID = Proof("identity", "Something that identifies the other side (name, phone, UPI ID, address)", 2)
P_AGREE = Proof("agreement", "Written agreement or contract", 3)
P_NOTICE = Proof("notice", "Copy of your notice with proof it was sent", 2)
P_WITNESS = Proof("witness", "Name and written account of a witness", 1)
P_PHOTO = Proof("photo", "Photos or video", 2)

NOTICE_STEP = StepT(
    "Send a written demand notice",
    "Generate the notice from the Documents tab, check every fact, sign it and send it by Speed Post "
    "with acknowledgement and by email or WhatsApp. Keep the postal receipt and tracking page: they prove the date.",
    "1-2 days", action="document:legal_notice")
WAIT_STEP = StepT(
    "Wait out the notice period",
    "Give the time stated in the notice (usually 15 days). Save any reply as evidence. Do not agree to a "
    "settlement verbally; ask for it in writing.", "15 days")


def _case_file_step(extra: str = "") -> StepT:
    return StepT("Put your case file together",
                 "Upload everything in the Evidence tab, then download the case file PDF. It lists each document, "
                 "what it proves and its fingerprint (SHA-256)." + extra, "1 day", action="casefile")


def _consumer_fit(f: Facts):
    value = amount(f)
    if value and value > 20_000_000:
        return -10, "Goods or services paid at over ₹2 crore go to the National Commission, not the District Commission."
    if value and value > 5_000_000:
        return -4, "Above ₹50 lakh paid, you would file at the State Commission instead of the District Commission."
    return 0, ""


LOK_ADALAT = Forum(
    "lok_adalat", "Lok Adalat (Legal Services Authority)",
    "A settlement sitting run by your District Legal Services Authority. If both sides agree, the award is "
    "final and enforceable like a court decree. It cannot decide the case if the other side refuses to settle.",
    cost=5, speed=4, ease=4, power=2, cost_note="No court fee", time_note="Usually 1-3 months",
    link="https://nalsa.gov.in",
    steps=(
        StepT("Contact your District Legal Services Authority (DLSA)",
              "Call 15100 (NALSA) or visit the DLSA office in the district court complex. Ask for a pre-litigation "
              "application for Lok Adalat.", "1 day", "https://nalsa.gov.in"),
        _case_file_step(),
        StepT("Submit the application with your case file",
              "Attach copies, not originals. The authority sends a notice to the other side.", "1-2 weeks"),
        StepT("Attend the sitting and negotiate",
              "Decide beforehand the lowest amount and latest date you will accept. Sign only what you agree with.",
              "1 day"),
        StepT("Collect the signed award",
              "Get a certified copy. If they do not pay, it can be executed like a civil court decree.", "Same day"),
    ))


def _civil(about: str, fee: str = "Court fee is a percentage of the claim and varies by state") -> Forum:
    return Forum(
        "civil_court", "Civil Court (recovery or injunction suit)", about,
        cost=2, speed=1, ease=1, power=5, cost_note=fee, time_note="Often 2-4 years",
        link="https://services.ecourts.gov.in",
        fits=lambda f: (-4, "The amount is small compared with what a full civil suit costs.")
        if (amount(f) or 10**9) < 50_000 else (0, ""),
        steps=(
            NOTICE_STEP, WAIT_STEP, _case_file_step(),
            StepT("Meet an advocate",
                  "A civil suit needs proper pleadings and valuation. If your income is low, or you are a woman, "
                  "SC/ST, a worker or a person with disability, you may qualify for a free legal aid advocate: call 15100.",
                  "1 week", "https://nalsa.gov.in"),
            StepT("File the suit",
                  "Your advocate files the plaint with documents and court fee. For a clear written debt, ask about a "
                  "summary suit under Order XXXVII of the Civil Procedure Code, which is faster.", "2-4 weeks"),
            StepT("Track hearings", "Use your CNR number on eCourts to follow dates and orders.", "Ongoing",
                  "https://services.ecourts.gov.in"),
        ))


HELPLINE_1930 = StepT(
    "Call 1930 right now",
    "This is the national cyber fraud helpline. Give the transaction ID (UTR), amount, time and the receiving "
    "UPI ID or account. Quick reports give banks a chance to hold the money before it moves on.",
    "Today", "tel:1930")

POLICE_STEP = StepT(
    "Give a written complaint at the police station",
    "Use the police complaint draft from the Documents tab. Any station must accept it, even if the incident "
    "happened elsewhere (Zero FIR, BNSS s.173). Ask for a free copy of the FIR, or a stamped receipt.",
    "1 day", action="document:police_complaint")
SP_STEP = StepT(
    "If police refuse, escalate in writing",
    "Send the same complaint by post to the Superintendent of Police (BNSS s.173(4)). If that fails, an advocate "
    "can apply to the Magistrate under BNSS s.175(3).", "1-2 weeks")


# --- categories ---------------------------------------------------------------------------------

CONSUMER = Category(
    "consumer", "Defective product or bad service", "package",
    "Refund refused, faulty product, order not delivered, poor service or misleading advertising.",
    {"refund": 3, "defective": 4, "product": 2, "warranty": 4, "seller": 2, "delivered": 2, "delivery": 2,
     "customer care": 3, "bought": 2, "purchase": 2, "ordered": 2, "amazon": 2, "flipkart": 2, "service centre": 3,
     "service center": 3, "replacement": 3, "faulty": 4, "damaged": 2, "invoice": 1, "consumer": 5, "flight": 2,
     "airline": 3, "insurance": 2, "hospital bill": 2, "coaching": 3, "course fee": 3, "gym": 2, "warranty claim": 4,
     "खराब": 3, "रिफंड": 4, "दुकानदार": 3, "রিফান্ড": 4, "ত্রুটি": 3, "kharab": 3},
    (Question("has_bill", "Do you have the bill, invoice or order confirmation?", "It proves you are a consumer and what you paid."),
     Question("personal_use", "Was it bought for personal use, not for resale or business?", "The Consumer Protection Act covers personal use and self-employment, not resale."),
     Question("complained_company", "Have you complained to the company in writing?", "Commissions look for a fair chance given to the company first.")),
    (Right("You can file a consumer complaint", "Consumer Protection Act 2019, s.2(7) and s.35",
           "Anyone who paid for goods or services for personal use can complain to the Consumer Commission, including for online purchases.",
           by_answer("personal_use", unknown=APPLIES)),
     Right("Refund, replacement or repair, with compensation", "Consumer Protection Act 2019, s.39",
           "The Commission can order the defect removed, goods replaced, the price refunded, and compensation for loss or harassment."),
     Right("You can file where you live or work", "Consumer Protection Act 2019, s.34(2)(d)",
           "You do not have to travel to the company's city. You may also ask for hearings by video."),
     Right("Protection from unfair trade practices", "Consumer Protection Act 2019, s.2(47)",
           "False claims, refusing a bill and refusing to take back defective goods within the promised time are unfair trade practices.", DEPENDS),
     Right("Marketplace duties for online orders", "Consumer Protection (E-Commerce) Rules 2020",
           "Online platforms must name a grievance officer, acknowledge complaints within 48 hours and resolve them within a month. Informal social media sellers are harder to hold to this.", DEPENDS),
     Right("Time limit: 2 years", "Consumer Protection Act 2019, s.69",
           "File within two years of the problem arising. A late complaint needs a good reason that the Commission accepts.",
           within_years(2))),
    (Claim("paid", "You paid for the product or service", (P_PAY, Proof("invoice", "Bill, invoice or order confirmation", 3))),
     Claim("defect", "It was defective, late or not delivered", (Proof("photo", "Photos or video of the defect", 3), Proof("report", "Service report or job sheet", 2), P_CHAT)),
     Claim("asked", "You asked the company to fix it and it did not", (Proof("chat", "Complaint emails, chats or ticket numbers", 3), P_NOTICE))),
    (Forum("nch", "National Consumer Helpline (1915)",
           "Free government mediation with the company before you file a case. Many large companies respond here.",
           cost=5, speed=5, ease=5, power=1, cost_note="Free", time_note="Usually a few weeks",
           link="https://consumerhelpline.gov.in",
           steps=(
               StepT("Complain to the company's grievance officer first", "Write by email so there is a dated record. Ask for a fix within a clear number of days.", "1 day"),
               StepT("Register your grievance with the helpline", "Call 1915, use the portal or the NCH app. Attach the bill and your complaint. Note the docket number.", "15 minutes", "https://consumerhelpline.gov.in"),
               StepT("Follow the docket", "Check the status weekly and save the company's reply in Evidence.", "2-4 weeks"),
               StepT("Not solved? Move to the Consumer Commission", "Switch your route to the District Commission. Your docket history becomes evidence.", ""))),
     Forum("consumer_commission", "District Consumer Commission (e-Jagriti)",
           "A consumer court that can order refund and compensation. You can file online and argue your own case without an advocate.",
           cost=4, speed=2, ease=3, power=5, cost_note="No fee if you paid up to ₹5 lakh; ₹200 up to ₹10 lakh",
           time_note="Law aims for 3-5 months; often longer", link="https://e-jagriti.gov.in", fits=_consumer_fit,
           steps=(NOTICE_STEP, WAIT_STEP, _case_file_step(),
                  StepT("Draft your consumer complaint", "Generate it from the Documents tab. State facts by date, what you paid, what went wrong and exactly what you want.", "1 day", action="document:consumer_complaint"),
                  StepT("File on e-Jagriti", "Register, choose the District Commission for your home or workplace, upload the complaint, affidavit and documents, and pay the fee if any. (e-Jagriti replaced e-Daakhil in January 2025.)", "1 day", "https://e-jagriti.gov.in"),
                  StepT("Attend the admission hearing", "The Commission decides on admission, normally within 21 days. Ask for video hearing if travel is hard.", "3-6 weeks"))),
     LOK_ADALAT),
    ("legal_notice", "consumer_complaint"), rules=("consumer_2y",))

ONLINE_FRAUD = Category(
    "online_fraud", "Online scam or payment fraud", "shield-alert",
    "Money lost through UPI, card, fake sellers, fake jobs, investment apps or 'digital arrest' calls.",
    {"scam": 5, "fraud": 5, "upi": 3, "cheated": 3, "otp": 4, "phishing": 5, "fake": 2, "hacked": 3, "blocked me": 4, "instagram": 1,
     "telegram": 2, "whatsapp": 0, "investment": 2, "trading app": 4, "digital arrest": 6, "lottery": 4, "kyc": 4, "unauthorised": 4,
     "unauthorized": 4, "debited": 3, "gpay": 2, "phonepe": 2, "paytm": 2, "cyber": 3, "part time job": 3, "part-time job": 3, "link": 1, "qr code": 3,
     "ठगी": 5, "धोखा": 4, "फ्रॉड": 5, "প্রতারণা": 5, "জালিয়াতি": 5, "dhoka": 4, "thagi": 5},
    (Question("reported_1930", "Have you reported it to 1930 or cybercrime.gov.in?", "Speed matters most: banks may still be able to hold the money."),
     Question("payment_mode", "How was the money taken?", "Different payment types have different dispute rules.", "choice", ("UPI", "Card", "Bank transfer", "Wallet", "Other")),
     Question("authorised", "Did you approve the payment yourself (entered PIN or OTP)?", "Payments made without your approval have stronger refund rules."),
     Question("bank_told", "Have you told your bank in writing?", "The bank's reply time starts from your written complaint."),
     Question("bank_date", "If yes, on what date?", "You can go to the RBI Ombudsman 30 days after this date.", "date", ())),
    (Right("Report to police through 1930 and the cybercrime portal", "BNSS 2023, s.173; Information Technology Act 2000",
           "Online financial fraud can be reported from anywhere in India. The complaint goes to your state's cyber police."),
     Right("Cheating is a criminal offence", "Bharatiya Nyaya Sanhita 2023, s.318(4)",
           "Dishonestly making someone hand over money is punishable with up to 7 years in prison and a fine."),
     Right("Pretending to be someone else is a separate offence", "BNS 2023, s.319(2); IT Act 2000, s.66D",
           "This covers fake bank officers, fake police and cloned accounts.", DEPENDS),
     Right("Limited liability for unauthorised payments", "RBI directions on customer liability in unauthorised electronic banking transactions",
           "If you did not approve the payment and told the bank within 3 working days, you may owe nothing. Sharing an OTP or PIN weakens this protection.",
           lambda f: LIMIT if yes(f, "authorised") else APPLIES if no(f, "authorised") else DEPENDS),
     Right("Complain to the RBI Ombudsman about the bank", "RBI Integrated Ombudsman Scheme 2026",
           "Free, if the bank or payment app has not replied within 30 days, or replied and you disagree. This is about the bank's service, not the scammer.",
           by_answer("bank_told", APPLIES, DEPENDS))),
    (Claim("lost", "Money left your account", (Proof("payment", "Bank or UPI statement showing the UTR number", 4),)),
     Claim("deceived", "You were deceived", (Proof("chat", "Screenshots of messages, ads, calls or websites", 3), Proof("photo", "Screen recording or profile screenshots", 1))),
     Claim("who", "Details of who received the money", (Proof("identity", "Phone number, UPI ID, account number or profile link", 3),)),
     Claim("reported", "You reported it quickly", (Proof("report", "1930 or cybercrime acknowledgement, bank complaint number", 3),))),
    (Forum("cybercrime", "1930 and cybercrime.gov.in",
           "The national system for reporting cyber fraud. It alerts banks to hold the money and sends the case to cyber police.",
           cost=5, speed=5, ease=5, power=4, cost_note="Free", time_note="Report today; police work varies",
           link="https://cybercrime.gov.in", fits=lambda f: (6, "Fast reporting gives the best chance of getting money back."),
           steps=(HELPLINE_1930,
                  StepT("Complete the online complaint", "Go to cybercrime.gov.in, choose Financial Fraud, and upload the statement and screenshots. Save the acknowledgement number.", "Today", "https://cybercrime.gov.in"),
                  StepT("Tell your bank in writing", "Report it in the bank or UPI app and send the bank letter from the Documents tab. Ask them to block and reverse the transaction and give a complaint number.", "Today", action="document:bank_letter"),
                  StepT("Secure your accounts", "Change passwords and UPI PIN, remove unknown devices, and uninstall any screen-sharing app you were asked to install.", "30 minutes"),
                  StepT("Follow up with cyber police", "Carry a printed complaint and your case file. If they do not register it, use the police escalation step.", "1 week"), SP_STEP)),
     Forum("police_fir", "Police station (FIR)", "For larger losses or when you know who did it. A registered FIR lets police freeze accounts and arrest.",
           cost=5, speed=3, ease=2, power=5, cost_note="Free", time_note="FIR same day; investigation takes months",
           steps=(HELPLINE_1930, POLICE_STEP, SP_STEP)),
     Forum("rbi_ombudsman", "RBI Ombudsman (against the bank or app)", "For when your bank or payment app ignored your complaint or refused a valid refund.",
           cost=5, speed=3, ease=4, power=3, cost_note="Free", time_note="A few months", link="https://cms.rbi.org.in",
           fits=lambda f: (0, "") if yes(f, "bank_told") else (-3, "You must complain to the bank first and wait up to 30 days."),
           steps=(StepT("Complain to the bank or payment app in writing", "Use the bank letter from Documents and keep the complaint number.", "Today", action="document:bank_letter"),
                  StepT("Wait 30 days or until they reply", "Save their reply.", "Up to 30 days"),
                  StepT("File on the RBI portal", "Upload your complaint, the bank's reply and the statement at cms.rbi.org.in, or call 14448 for help.", "30 minutes", "https://cms.rbi.org.in")))),
    ("police_complaint", "bank_letter"), rules=("fraud_bank_3d", "rbi_30d"))

TENANCY = Category(
    "tenancy", "Landlord, rent or security deposit", "house",
    "Deposit not returned, sudden eviction, cut electricity or water, unfair rent increase.",
    {"landlord": 5, "tenant": 5, "deposit": 3, "security deposit": 5, "rent": 4, "flat": 2, "apartment": 2, "pg": 3, "hostel": 2, "evict": 5,
     "eviction": 5, "vacate": 4, "vacated": 4, "moved out": 4, "lease": 4, "lock-in": 3, "broker": 2, "owner": 1, "room": 1,
     "मकान मालिक": 6, "किराया": 5, "किराये": 5, "जमा": 2, "বাড়িওয়ালা": 6, "ভাড়া": 5, "জামানত": 4, "makan malik": 6, "kiraya": 5, "makaan": 4},
    (Question("agreement", "Do you have a written rent agreement?", "It fixes the deposit, notice period and deductions."),
     Question("vacated", "Have you moved out and returned the keys?", "The deposit is normally due when you hand back the property."),
     Question("handover_proof", "Do you have proof of handover (photos, messages, key receipt)?", "It answers claims of damage or late return."),
     Question("being_evicted", "Is the owner forcing you out or cutting water or electricity?", "That needs urgent action, not just a notice.")),
    (Right("Return of your security deposit", "Your rent agreement; Indian Contract Act 1872, s.73; Model Tenancy Act 2021, s.11 where adopted",
           "The owner must return the deposit after fair, proven deductions. The Model Tenancy Act says this is due when the premises are handed back. Normal wear and tear is not damage.",
           by_answer("vacated", APPLIES, DEPENDS)),
     Right("No eviction without due process", "State rent law; Model Tenancy Act 2021, s.21 where adopted",
           "An owner cannot lock you out or remove your things. They need an order from the Rent Authority or court."),
     Right("No cutting of water or electricity", "Model Tenancy Act 2021, s.20 where adopted; state rent laws",
           "Essential supplies cannot be used as pressure. The Rent Authority can order them restored.",
           by_answer("being_evicted", APPLIES, DEPENDS)),
     Right("Threats and forced entry are offences", "BNS 2023, s.329 and s.351",
           "Criminal trespass and criminal intimidation can be reported to police.", by_answer("being_evicted", DEPENDS, None)),
     Right("A missing written agreement makes it harder", "Registration Act 1908; state tenancy rules",
           "Oral tenancies are still valid, but you will need payments, messages and witnesses to prove the terms.",
           lambda f: LIMIT if no(f, "agreement") else None if yes(f, "agreement") else DEPENDS),
     Right("Time limit: 3 years to recover money", "Limitation Act 1963", "A suit to recover a deposit is normally filed within three years of it becoming due.", within_years(3))),
    (Claim("deposit", "You paid the deposit", (Proof("payment", "Bank transfer, UPI record or receipt for the deposit", 4), Proof("agreement", "Rent agreement mentioning the deposit", 3))),
     Claim("terms", "What was agreed", (P_AGREE, P_CHAT)),
     Claim("handover", "You left the place in good condition", (Proof("photo", "Move-out photos or video", 3), Proof("chat", "Handover message or key receipt", 2), P_WITNESS)),
     Claim("demand", "You asked for it back", (Proof("chat", "Messages asking for the refund", 2), P_NOTICE))),
    (Forum("notice_settle", "Demand notice and settlement", "A dated, formal notice settles many deposit disputes without any court.",
           cost=5, speed=5, ease=5, power=1, cost_note="Postage only", time_note="2-4 weeks",
           steps=(NOTICE_STEP, WAIT_STEP,
                  StepT("Record the result", "If they pay, get written confirmation and mark the case resolved. If not, choose the Rent Authority or Lok Adalat next.", ""))),
     Forum("rent_authority", "Rent Authority or Rent Controller", "The specialised authority for rent disputes in your state. Usually quicker and cheaper than civil court.",
           cost=4, speed=3, ease=3, power=4, cost_note="Low fee, set by state", time_note="A few months",
           fits=lambda f: (4, "It can act quickly on illegal eviction and cut supplies.") if yes(f, "being_evicted") else (0, "Check that your state's rent law covers your property and rent."),
           steps=(NOTICE_STEP, WAIT_STEP,
                  StepT("Find the right authority", "Ask at the district court or Collector's office, or call 15100, which authority handles rent disputes in your area. States differ.", "1-2 days", "https://nalsa.gov.in"),
                  _case_file_step(), StepT("File your application", "Attach the agreement, payment proof, notice and photos. Ask for an interim order if supplies are cut.", "1 week"),
                  StepT("Attend the hearing", "Bring originals. Explain in date order.", "1-3 months"))),
     LOK_ADALAT, _civil("A regular suit to recover money or stop an unlawful eviction.")),
    ("legal_notice", "police_complaint"), rules=("money_3y",))

EMPLOYMENT = Category(
    "employment", "Salary, job or termination", "briefcase",
    "Unpaid salary, withheld final settlement, sudden termination, PF problems or documents held back.",
    {"salary": 5, "wages": 5, "employer": 4, "company": 1, "job": 2, "fired": 4, "terminated": 5, "termination": 5, "resigned": 4, "resignation": 4,
     "notice period": 4, "full and final": 5, "relieving letter": 5, "experience letter": 5, "hr": 3, "boss": 3, "manager": 1, "office": 1, "pf": 3, "provident": 4,
     "gratuity": 5, "overtime": 4, "internship": 3, "stipend": 4, "bond": 2, "layoff": 5, "laid off": 5,
     "वेतन": 5, "तनख्वाह": 5, "सैलरी": 5, "नौकरी": 4, "বেতন": 5, "চাকরি": 4, "tankhwah": 5, "naukri": 4},
    (Question("job_proof", "Do you have an offer letter, payslips or bank credits?", "They prove employment and your pay."),
     Question("employment_status", "What is your situation?", "Final wages rules depend on whether you have left.", "choice", ("Still working there", "I resigned", "I was removed", "Contract ended")),
     Question("is_worker", "Was your role mainly managerial or supervisory?", "Some protections, like the Labour Court, are for 'workers' and not managers.")),
    (Right("Full wages on time", "Code on Wages 2019, s.17",
           "Monthly wages must be paid within 7 days after the month ends."),
     Right("Final wages within 2 working days of leaving", "Code on Wages 2019, s.17(2)",
           "If you resign, are removed or the unit closes, wages due must be paid within two working days.",
           lambda f: DEPENDS if ans(f, "employment_status") in ("", "Still working there") else APPLIES),
     Right("Claim unpaid wages with compensation", "Code on Wages 2019, s.45",
           "The authority can order payment plus compensation of up to ten times the claim. File within 3 years.", within_years(3)),
     Right("Only lawful deductions", "Code on Wages 2019, s.18",
           "An employer can deduct only for listed reasons, and total deductions normally cannot cross 50% of wages."),
     Right("Challenge unfair termination", "Industrial Relations Code 2020",
           "'Workers' can raise a dispute through the conciliation officer and Industrial Tribunal. Managers usually rely on their contract instead.",
           lambda f: LIMIT if yes(f, "is_worker") else DEPENDS),
     Right("Gratuity and provident fund", "Code on Social Security 2020",
           "PF belongs to you whatever the dispute. Gratuity is generally due after 5 years of service, or 1 year for fixed-term staff.", DEPENDS)),
    (Claim("employed", "You worked there", (Proof("employment", "Offer letter, ID card or appointment letter", 3), Proof("payment", "Bank statement with salary credits", 3))),
     Claim("pay", "How much you were paid", (Proof("employment", "Payslips or offer letter with pay details", 3), Proof("payment", "Salary credits", 2))),
     Claim("unpaid", "What is still unpaid", (Proof("payment", "Statement showing the missing months", 3), Proof("chat", "HR emails or messages admitting dues", 3), Proof("report", "Attendance or timesheets", 1))),
     Claim("asked", "You asked for payment", (P_NOTICE, P_CHAT))),
    (Forum("samadhan", "Labour Commissioner (Samadhan portal)", "Conciliation by the labour department. Free, and employers usually respond because inspections can follow.",
           cost=5, speed=4, ease=4, power=3, cost_note="Free", time_note="1-3 months", link="https://samadhan.labour.gov.in",
           steps=(NOTICE_STEP, StepT("Wait for a reply", "Keep it short: 7-15 days is enough.", "7-15 days"), _case_file_step(),
                  StepT("File with the labour office", "Use the Samadhan portal for central-sector employers, or your state labour department for most private companies. Attach the labour complaint draft.", "1 day", "https://samadhan.labour.gov.in", "document:labour_complaint"),
                  StepT("Attend conciliation", "The officer calls both sides. Bring your calculation of dues.", "2-6 weeks"))),
     Forum("wage_authority", "Claims authority under the Code on Wages", "Decides unpaid wage claims and can add compensation.",
           cost=4, speed=3, ease=3, power=5, cost_note="Little or no fee", time_note="Target of 3 months; often longer",
           steps=(NOTICE_STEP, _case_file_step(),
                  StepT("File a wage claim", "Apply to the authority for your area. The labour office will tell you who it is. You, a union or an inspector can file.", "1 week", action="document:labour_complaint"),
                  StepT("Attend hearings", "The burden is on the employer to show wages were paid.", "3+ months"))),
     LOK_ADALAT, _civil("A suit on your contract. Mostly for managers and consultants who are outside labour law.")),
    ("legal_notice", "labour_complaint"), rules=("money_3y",))

CHEQUE = Category(
    "cheque_bounce", "Cheque bounce", "receipt",
    "A cheque given to you was returned unpaid by the bank.",
    {"cheque": 6, "check bounced": 6, "bounced": 5, "dishonour": 6, "dishonor": 6, "insufficient funds": 5, "return memo": 6, "चेक": 6, "চেক": 6, "cheque bounce": 8},
    (Question("memo_date", "What date is on the bank's return memo?", "You have only 30 days from learning of the return to send the notice.", "date", ()),
     Question("notice_date", "If you sent a notice, when did they receive it?", "They get 15 days to pay from that date. Leave blank if not sent.", "date", ()),
     Question("debt_proof", "Can you show the cheque was for a real debt?", "The offence needs a legally payable debt, not a gift.")),
    (Right("Criminal complaint for a bounced cheque", "Negotiable Instruments Act 1881, s.138",
           "Punishable with up to 2 years in prison, or a fine of up to twice the cheque amount, or both. Every deadline must be met exactly."),
     Right("The law presumes the cheque was for a debt", "Negotiable Instruments Act 1881, s.139",
           "The other side has to prove otherwise.", by_answer("debt_proof", APPLIES, DEPENDS)),
     Right("Interim compensation during the case", "Negotiable Instruments Act 1881, s.143A",
           "The court may order up to 20% of the cheque amount early in the case.", DEPENDS),
     Right("Strict timelines", "Negotiable Instruments Act 1881, s.138 and s.142",
           "Notice within 30 days of the bank's return information, 15 days to pay, then a complaint within one month. A missed notice can sometimes be cured by presenting the cheque again while it is still valid.",
           lambda f: LIMIT if (d := parse_iso(ans(f, "memo_date"))) and (date.today() - d).days > 30 and not ans(f, "notice_date") else DEPENDS)),
    (Claim("cheque", "The cheque and why it was returned", (Proof("cheque", "Cheque copy and bank return memo", 5),)),
     Claim("debt", "The money was owed to you", (P_AGREE, Proof("invoice", "Invoice or loan record", 3), P_CHAT)),
     Claim("notice", "You sent the notice in time", (Proof("notice", "Notice, postal receipt and tracking page", 5),))),
    (Forum("s138", "Magistrate court (s.138 complaint)", "The usual and strongest route. The risk of conviction makes many people pay before trial.",
           cost=3, speed=3, ease=2, power=5, cost_note="Court fee varies by state, plus advocate", time_note="6 months to 2 years", fits=lambda f: (6, "This is the specific remedy the law gives for a bounced cheque."),
           steps=(StepT("Send the s.138 notice within 30 days", "Generate the notice from Documents. It must demand the cheque amount and give 15 days from receipt. Send by Speed Post with acknowledgement.", "Within 30 days of the memo", action="document:legal_notice"),
                  StepT("Track delivery", "Save the tracking page. The 15 days run from the date they receive it.", "3-7 days"),
                  StepT("Wait 15 days for payment", "If they pay the cheque amount, the matter ends.", "15 days"),
                  _case_file_step(" Keep the original cheque and memo safe."),
                  StepT("File the complaint within one month", "An advocate files it at the Magistrate court for your bank branch's area. Do not miss this date.", "Within 1 month"))),
     LOK_ADALAT, _civil("A summary suit to recover the money. Can run alongside the criminal complaint.")),
    ("legal_notice",), rules=("cheque",))

MONEY = Category(
    "money_recovery", "Money owed or broken contract", "hand-coins",
    "Freelance or vendor payment pending, loan not returned, client or partner broke an agreement.",
    {"owes": 5, "owe": 4, "loan": 3, "lent": 5, "borrowed": 5, "client": 4, "freelance": 5, "freelancer": 5, "unpaid invoice": 6, "payment pending": 5, "vendor": 4,
     "contract": 3, "not paid": 3, "agreement": 1, "project": 2, "startup": 2, "msme": 4, "partner": 1, "friend": 2, "return my money": 4, "advance": 2,
     "उधार": 6, "पैसे वापस": 3, "ধার": 5, "udhaar": 6, "udhar": 6},
    (Question("agreement", "Is there anything in writing (contract, email, chat)?", "Written terms make the claim much stronger."),
     Question("invoice", "Did you raise an invoice or ask for payment in writing?", "It fixes the amount and due date."),
     Question("msme", "Are you registered as an MSME (Udyam)?", "Registered micro and small businesses have a special recovery route with interest.")),
    (Right("Recover what is owed, with damages", "Indian Contract Act 1872, s.73 and s.74", "If someone breaks an agreement, you can claim the money and the ordinary loss it caused."),
     Right("Emails and chats can form a contract", "Information Technology Act 2000, s.10A", "An agreement made by email or message can be enforced. Keep them unedited on your phone.", by_answer("agreement", APPLIES, DEPENDS)),
     Right("MSME delayed payment with compound interest", "MSMED Act 2006, s.15 to s.18", "Buyers must pay within the agreed time, at most 45 days. After that interest runs at three times the RBI bank rate.", by_answer("msme", APPLIES, None)),
     Right("Non-payment alone is usually a civil matter", "BNS 2023, s.316 and s.318", "Police act on cheating only if there was dishonest intent from the start. A plain unpaid debt goes to civil forums.", LIMIT),
     Right("Time limit: 3 years", "Limitation Act 1963", "Count from the date payment became due. A written acknowledgement of the debt can restart it.", within_years(3))),
    (Claim("deal", "What was agreed", (P_AGREE, P_CHAT)),
     Claim("performed", "You did your part or gave the money", (Proof("payment", "Transfer record for the loan or advance", 3), Proof("work", "Delivered work, files or acceptance email", 3))),
     Claim("due", "The amount due and unpaid", (Proof("invoice", "Invoice or written demand", 3), P_CHAT)),
     Claim("demand", "You asked for payment", (P_NOTICE,))),
    (Forum("notice_settle", "Demand notice and settlement", "A formal notice with a clear date often gets paid without a court.",
           cost=5, speed=5, ease=5, power=1, cost_note="Postage only", time_note="2-4 weeks",
           steps=(NOTICE_STEP, WAIT_STEP, StepT("Settle in writing", "If they agree to pay in parts, write down dates and amounts and get it signed or confirmed by email.", ""))),
     Forum("msme", "MSME Samadhaan (Facilitation Council)", "For registered micro and small enterprises whose buyer has not paid within 45 days.",
           cost=5, speed=3, ease=4, power=4, cost_note="Free", time_note="Target 90 days; often longer", link="https://samadhaan.msme.gov.in",
           fits=lambda f: (5, "You are MSME registered, so statutory interest applies.") if yes(f, "msme") else None,
           steps=(NOTICE_STEP, StepT("File on MSME Samadhaan", "Log in with your Udyam number, add the buyer, invoices and work order.", "1 hour", "https://samadhaan.msme.gov.in"),
                  StepT("Attend conciliation, then arbitration", "The Council first tries to settle, then decides. Its award is enforceable.", "3+ months"))),
     LOK_ADALAT, _civil("A recovery suit. If you have a signed contract or invoice, ask about a faster summary suit.")),
    ("legal_notice",), rules=("money_3y",))

PROPERTY = Category(
    "property", "Property, builder or land", "building-2",
    "Builder delay, possession or title dispute, encroachment, family partition.",
    {"property": 4, "builder": 6, "possession": 4, "land": 4, "plot": 4, "encroach": 6, "encroachment": 6, "partition": 5, "inheritance": 5, "ancestral": 5, "will": 1, "registry": 4,
     "sale deed": 5, "rera": 6, "title": 2, "neighbour": 2, "flat delivery": 5, "under construction": 4, "ज़मीन": 5, "जमीन": 5, "संपत्ति": 5, "জমি": 5, "সম্পত্তি": 5, "zameen": 5},
    (Question("is_builder", "Is the dispute with a builder or developer?", "RERA gives home buyers a faster route."),
     Question("has_title", "Do you have a registered sale deed, agreement or title papers?", "Property claims depend on documents."),
     Question("in_possession", "Are you in possession of the property now?", "It decides what you should ask the court for first.")),
    (Right("Refund with interest, or interest for delay, from a builder", "Real Estate (Regulation and Development) Act 2016, s.18",
           "If possession is late, you can leave the project and get a refund with interest, or stay and get monthly interest until handover.", by_answer("is_builder", APPLIES, None)),
     Right("Stop interference with your possession", "Code of Civil Procedure 1908, Order XXXIX", "A court can order everyone to keep things as they are while the case runs.", by_answer("in_possession", APPLIES, DEPENDS)),
     Right("Quick recovery if you were thrown out", "Specific Relief Act 1963, s.6", "If removed without due process, you can sue for possession within 6 months without proving title.", by_answer("in_possession", None, DEPENDS)),
     Right("Make the seller honour an agreement", "Specific Relief Act 1963, s.10", "A court can order the sale to be completed. File within 3 years of the agreed date.", DEPENDS),
     Right("Long possession by others can defeat your claim", "Limitation Act 1963, Art. 65", "After 12 years of open, hostile possession by someone else, your right to recover the property can be lost.", LIMIT)),
    (Claim("title", "Your right to the property", (Proof("title", "Sale deed, agreement, will or mutation record", 5),)),
     Claim("payment", "What you paid", (P_PAY,)),
     Claim("breach", "What the other side did", (P_PHOTO, P_CHAT, Proof("report", "Survey report or brochure with promised dates", 2)))),
    (Forum("rera", "State RERA authority", "For home buyers against builders and agents. File online; an advocate is optional.",
           cost=4, speed=3, ease=3, power=4, cost_note="Fixed fee, about ₹1,000-₹5,000 by state", time_note="Target 60 days; often longer",
           fits=lambda f: (6, "RERA is made for disputes with builders.") if yes(f, "is_builder") else None if no(f, "is_builder") else (-2, "Only if the dispute is with a builder or agent."),
           steps=(StepT("Check the project's RERA registration", "Search your state RERA website for the promised completion date. Save a copy.", "30 minutes"), NOTICE_STEP, WAIT_STEP, _case_file_step(),
                  StepT("File the complaint on your state RERA portal", "Say clearly whether you want a refund with interest or interest for delay.", "1 day"),
                  StepT("Attend hearings", "Many states allow video hearings.", "2-6 months"))),
     _civil("For title, possession, partition and encroachment. Urgent orders are possible on the first day."), LOK_ADALAT),
    ("legal_notice",), rules=("property",))

DOMESTIC = Category(
    "domestic_violence", "Violence or abuse at home", "heart-handshake",
    "Physical, emotional, sexual or economic abuse by a partner or family member.",
    {"husband": 3, "wife": 2, "in-laws": 5, "in laws": 5, "dowry": 7, "domestic violence": 8, "beats": 5, "beat me": 6, "beating": 5, "slapped": 5, "abusive": 4, "abuse": 4, "hits me": 6, "hit me": 4,
     "marital": 4, "throws me out": 4, "maintenance": 3, "custody": 2, "पति": 4, "ससुराल": 6, "दहेज": 7, "मारपीट": 6, "মারধর": 6, "যৌতুক": 7, "স্বামী": 4, "pati": 3, "dahej": 7, "sasural": 6, "maarta": 5},
    (Question("safe_now", "Are you safe right now?", "If not, call 112 or 181 before anything else."),
     Question("lives_together", "Do you live, or have you lived, in the same home?", "The Act covers people in a domestic relationship."),
     Question("medical", "Have you seen a doctor about any injury?", "A medical record made soon after is strong evidence.")),
    (Right("Protection order", "Protection of Women from Domestic Violence Act 2005, s.18", "A Magistrate can order the person to stop the abuse and not contact or come near you."),
     Right("Stay in the shared home", "PWDVA 2005, s.17 and s.19", "You cannot be thrown out of the shared household, whoever owns it.", by_answer("lives_together", APPLIES, DEPENDS)),
     Right("Money for expenses and maintenance", "PWDVA 2005, s.20; BNSS 2023, s.144", "You can claim medical costs, loss of earnings and monthly support for you and your children."),
     Right("Temporary custody of children", "PWDVA 2005, s.21", "You can ask for this in the same application.", DEPENDS),
     Right("Cruelty by husband or his relatives is a crime", "BNS 2023, s.85 and s.86", "Punishable with up to 3 years in prison. Police can register an FIR.", DEPENDS),
     Right("Free medical care and free legal aid", "BNSS 2023, s.397; Legal Services Authorities Act 1987, s.12", "Hospitals must treat victims of sexual offences and acid attacks free. Every woman is entitled to a free legal aid advocate, whatever her income.")),
    (Claim("abuse", "What happened", (Proof("photo", "Photos of injuries or damage", 3), Proof("medical", "Doctor's or hospital record", 4), P_CHAT, P_WITNESS)),
     Claim("relationship", "Your relationship and shared home", (Proof("identity", "Marriage certificate, address proof or family photos", 3),)),
     Claim("pattern", "That it happened more than once", (Proof("report", "Earlier complaints or a dated diary", 3), P_CHAT))),
    (Forum("one_stop", "One Stop Centre and women's helpline (181)", "Shelter, medical help, police support and a counsellor in one place. Free and confidential.",
           cost=5, speed=5, ease=5, power=3, cost_note="Free", time_note="Available 24x7", link="tel:181", fits=lambda f: (8, "Your safety comes first."),
           steps=(StepT("If you are in danger, call 112", "Police emergency. Say you need help at home and give the address.", "Now", "tel:112"),
                  StepT("Call 181 or visit a One Stop Centre", "They arrange shelter, a doctor, police help and a legal aid lawyer. You do not need any papers.", "Today", "tel:181"),
                  StepT("See a doctor", "Ask for injuries to be recorded in writing, with date and cause. Keep a copy.", "As soon as you can"),
                  StepT("Save evidence somewhere only you can open", "Use the private safe space rather than this case page if someone checks your phone.", "", "/daily"),
                  StepT("Ask for a Protection Officer", "They help you apply for protection, residence and money orders, free of charge.", "This week"))),
     Forum("dv_magistrate", "Magistrate under the Domestic Violence Act", "One application for protection, residence, maintenance and custody.",
           cost=4, speed=3, ease=3, power=5, cost_note="No court fee; free legal aid", time_note="First hearing usually within days", link="https://nalsa.gov.in",
           steps=(StepT("Get a free advocate", "Call 15100 (NALSA). Every woman qualifies.", "1-2 days", "tel:15100"),
                  StepT("Prepare your account", "Write what happened in date order. Exact words and injuries matter more than legal terms.", "1-2 days"),
                  StepT("File the application under s.12", "Through your advocate or the Protection Officer. Ask for interim orders the same day.", "1 week"),
                  StepT("Attend the first hearing", "The Magistrate aims to fix it within 3 days of the application.", "1 week"))),
     Forum("police_fir", "Police complaint", "For assault, threats, dowry demands or if you want criminal action.", cost=5, speed=4, ease=2, power=5, cost_note="Free", time_note="Same day",
           steps=(POLICE_STEP, SP_STEP))),
    ("police_complaint",), sensitive=True)

WORKPLACE = Category(
    "workplace_harassment", "Sexual harassment at work", "scale",
    "Unwelcome remarks, messages, touching or demands from anyone connected with work.",
    {"posh": 7, "sexual harassment": 8, "colleague": 3, "inappropriate": 4, "touched": 5, "unwelcome": 5, "sexual favour": 7, "internal committee": 6, "icc": 5, "lewd": 5, "यौन उत्पीड़न": 8, "যৌন হয়রানি": 8},
    (Question("ten_staff", "Does the workplace have 10 or more people?", "Then it must have an Internal Committee."),
     Question("still_work", "Do you still work with this person?", "You can ask for transfer or leave while the inquiry runs."),
     Question("last_incident", "When was the last incident?", "The complaint should be within 3 months of it.", "date", ())),
    (Right("A fair inquiry by the Internal Committee", "POSH Act 2013, s.4, s.9 and s.11", "The Committee must finish its inquiry within 90 days. Its presiding officer must be a senior woman employee."),
     Right("Complain to the Local Committee if there is none", "POSH Act 2013, s.6", "Small workplaces, domestic workers and complaints against the employer go to the District Local Committee.", by_answer("ten_staff", DEPENDS, APPLIES)),
     Right("Interim relief", "POSH Act 2013, s.12", "You can ask for a transfer, up to 3 months of leave, or that the person stops assessing your work."),
     Right("Confidentiality", "POSH Act 2013, s.16", "Names and details of the complaint cannot be made public."),
     Right("Criminal complaint as well", "BNS 2023, s.74, s.75, s.78 and s.79", "Sexual harassment, assault, stalking and insulting modesty are offences. You can do both.", DEPENDS),
     Right("Time limit: 3 months, extendable", "POSH Act 2013, s.9(1)", "The Committee can allow 3 more months if you explain the delay in writing.",
           lambda f: LIMIT if (d := parse_iso(ans(f, "last_incident") or f.get("incident_date"))) and (date.today() - d).days > 92 else DEPENDS)),
    (Claim("incident", "What happened", (Proof("chat", "Messages, emails or call logs", 4), P_WITNESS, Proof("report", "Your dated notes of each incident", 2))),
     Claim("work", "The link to work", (Proof("employment", "ID card, offer letter or work email", 3),))),
    (Forum("internal_committee", "Internal Committee (or Local Committee)", "The specific legal process for harassment at work.", cost=5, speed=4, ease=4, power=4, cost_note="Free", time_note="Inquiry within 90 days",
           link="https://shebox.wcd.gov.in", fits=lambda f: (5, "This is the process the law creates for exactly this."),
           steps=(StepT("Write down each incident", "Date, place, words used, who was near. Do it today while memory is fresh.", "1 day"),
                  StepT("Draft the complaint", "Generate it from Documents. Keep to facts.", "1 day", action="document:posh_complaint"),
                  StepT("Submit within 3 months", "Send it to the Internal Committee by email and ask for acknowledgement. You can also file on SHe-Box.", "Same day", "https://shebox.wcd.gov.in"),
                  StepT("Ask for interim relief", "Request transfer or leave in the same complaint if you need it.", ""),
                  StepT("Take part in the inquiry", "You may bring witnesses. You need not face the person if it is distressing; ask for separate sittings.", "Up to 90 days"))),
     Forum("police_fir", "Police complaint", "For assault, stalking or threats.", cost=5, speed=4, ease=2, power=5, cost_note="Free", time_note="Same day", steps=(POLICE_STEP, SP_STEP)),
     Forum("ncw", "National Commission for Women", "Follows up when the employer or police do not act.", cost=5, speed=3, ease=4, power=2, cost_note="Free", time_note="Varies", link="https://ncwapps.nic.in",
           steps=(StepT("Register online or call 7827170170", "The 24x7 helpline can guide and refer you.", "Today", "tel:7827170170"),))),
    ("posh_complaint", "police_complaint"), sensitive=True, rules=("posh_3m",))

HARASSMENT = Category(
    "harassment", "Threats, stalking or online harassment", "siren",
    "Threats, blackmail, stalking, fake profiles, leaked photos or repeated abuse.",
    {"threat": 4, "threatened": 4, "threatening": 5, "blackmail": 7, "stalking": 7, "stalker": 7, "follows me": 5, "morphed": 7, "private photos": 7, "nudes": 7, "fake profile": 5, "harass": 4, "harassing": 5, "harassment": 4,
     "recovery agent": 6, "loan app": 6, "extortion": 6, "defame": 5, "defamation": 5, "धमकी": 6, "ब्लैकमेल": 7, "হুমকি": 6, "ব্ল্যাকমেল": 7, "dhamki": 6},
    (Question("safe_now", "Are you safe right now?", "If not, call 112 first."),
     Question("know_person", "Do you know who is doing this?", "Police can still act if you do not."),
     Question("intimate_images", "Are private photos or videos involved?", "Platforms must act quickly on these.")),
    (Right("Threats are an offence", "BNS 2023, s.351", "Criminal intimidation carries up to 2 years, or up to 7 years for threats of death or serious harm."),
     Right("Stalking, including online", "BNS 2023, s.78", "Repeatedly following, contacting or monitoring a woman despite clear disinterest is an offence.", DEPENDS),
     Right("Blackmail for money", "BNS 2023, s.308", "Extortion covers demands backed by fear, including threats to share photos.", DEPENDS),
     Right("Removal of intimate images", "IT Act 2000, s.66E and s.67A; IT Rules 2021, rule 3(2)", "Platforms must remove intimate or morphed images quickly after a complaint by the person shown.", by_answer("intimate_images", APPLIES, None)),
     Right("Protection from loan recovery abuse", "RBI fair practice directions for lenders", "Recovery agents cannot threaten you, contact your friends or call at odd hours.", DEPENDS)),
    (Claim("acts", "What was said or done", (Proof("chat", "Screenshots with date, number and profile link visible", 4), Proof("photo", "Call recordings or video", 2), P_WITNESS)),
     Claim("who", "Who did it", (Proof("identity", "Phone number, profile URL or email address", 3),)),
     Claim("repeat", "That it was repeated", (Proof("report", "A dated log or earlier complaints", 2),))),
    (Forum("cybercrime", "cybercrime.gov.in", "For anything online. Women and children can report without giving their name.", cost=5, speed=4, ease=5, power=4, cost_note="Free", time_note="Report today", link="https://cybercrime.gov.in",
           steps=(StepT("If you are in danger, call 112", "Women can also call 181.", "Now", "tel:112"),
                  StepT("Save proof before you block", "Take screenshots that show the profile link, number, date and time. Add them to Evidence.", "Today"),
                  StepT("Report on the cybercrime portal", "Choose the women and children section for intimate images; you may stay anonymous.", "Today", "https://cybercrime.gov.in"),
                  StepT("Report to the platform", "Use its report tool and write to its grievance officer. For intimate images, StopNCII.org can help block re-uploads.", "Today", "https://stopncii.org"), POLICE_STEP)),
     Forum("police_fir", "Police station (FIR)", "For threats to life, stalking in person, extortion or a known person.", cost=5, speed=4, ease=2, power=5, cost_note="Free", time_note="Same day",
           fits=lambda f: (3, "You may be in danger, so involve the police now.") if no(f, "safe_now") else (0, ""), steps=(POLICE_STEP, SP_STEP))),
    ("police_complaint",), sensitive=True)

OTHER = Category(
    "other", "Something else", "circle-help",
    "Tell us in your own words and we will help you find the right place to go.", {},
    (Question("goal", "What would a good outcome look like?", "It helps choose between settlement, complaint and court.", "text", ()),
     Question("govt", "Is it about a government office or service?", "Government complaints go to CPGRAMS or RTI.")),
    (Right("Free legal aid", "Legal Services Authorities Act 1987, s.12", "Women, children, SC/ST members, workers, people with disabilities and low-income applicants can get a free advocate.", DEPENDS),
     Right("Information from public offices", "Right to Information Act 2005, s.6 and s.7", "You can ask any public authority for records. They must normally reply within 30 days.", by_answer("govt", APPLIES, None)),
     Right("Refuse to be rushed", "Constitution of India, Art. 21 and 39A", "You are entitled to a fair process and time to take advice before signing or paying anything.")),
    (Claim("facts", "What happened", (P_CHAT, P_PHOTO, P_WITNESS)), Claim("loss", "What you lost", (P_PAY,))),
    (Forum("legal_aid", "Free legal aid (NALSA 15100)", "Talk to a legal services advocate who can point you to the right forum.", cost=5, speed=4, ease=5, power=2, cost_note="Free if eligible", time_note="A few days", link="https://nalsa.gov.in",
           steps=(StepT("Call 15100", "Explain your problem in two or three sentences and ask which authority handles it.", "Today", "tel:15100"), _case_file_step(),
                  StepT("Visit the District Legal Services Authority", "It is in the district court complex. Take ID and your case file.", "1 day"))),
     Forum("cpgrams", "CPGRAMS public grievance portal", "For complaints about any government department.", cost=5, speed=4, ease=5, power=3, cost_note="Free", time_note="About 21 days", link="https://pgportal.gov.in",
           fits=lambda f: (6, "This is the official channel for government complaints.") if yes(f, "govt") else None if no(f, "govt") else (-2, "Only for government departments."),
           steps=(StepT("Register your grievance", "Choose the ministry or state, describe the issue and upload proof.", "20 minutes", "https://pgportal.gov.in"),
                  StepT("Track and appeal", "If you are not satisfied, file an appeal on the same portal within 30 days.", "3-4 weeks"))),
     LOK_ADALAT),
    ("legal_notice", "police_complaint"))

CATEGORIES: dict[str, Category] = {c.key: c for c in (
    TENANCY, EMPLOYMENT, CONSUMER, ONLINE_FRAUD, MONEY, CHEQUE, PROPERTY, HARASSMENT, WORKPLACE, DOMESTIC, OTHER)}

EVIDENCE_KINDS = {
    "payment": "Payment proof", "invoice": "Bill or invoice", "agreement": "Agreement or contract", "chat": "Messages or emails",
    "photo": "Photo or video", "notice": "Notice or postal receipt", "report": "Complaint, report or record", "identity": "Identity of the other side",
    "employment": "Employment record", "cheque": "Cheque or return memo", "title": "Property papers", "medical": "Medical record",
    "work": "Work delivered", "witness": "Witness account", "other": "Other"}

HELPLINES = (
    ("112", "Emergency (police, fire, ambulance)"), ("181", "Women's helpline"), ("1930", "Cyber fraud helpline"),
    ("15100", "Free legal aid (NALSA)"), ("1915", "National Consumer Helpline"), ("1098", "Child helpline"),
    ("7827170170", "National Commission for Women, 24x7"), ("14567", "Senior citizens' helpline"))

PORTALS = (
    ("e-Jagriti", "https://e-jagriti.gov.in", "File and track consumer commission cases", "consumer", "No fee when you paid up to ₹5 lakh"),
    ("National Consumer Helpline", "https://consumerhelpline.gov.in", "Free mediation with companies, or call 1915", "consumer", "Free"),
    ("National Cyber Crime Portal", "https://cybercrime.gov.in", "Report online fraud and harassment, or call 1930", "cyber", "Free"),
    ("Sanchar Saathi (Chakshu)", "https://sancharsaathi.gov.in", "Report scam calls and SMS; check numbers in your name", "cyber", "Free"),
    ("RBI Complaint Management System", "https://cms.rbi.org.in", "Complain about banks, UPI apps and lenders", "money", "Free, after 30 days with the bank"),
    ("MSME Samadhaan", "https://samadhaan.msme.gov.in", "Delayed payments to micro and small enterprises", "money", "Free, needs Udyam registration"),
    ("Samadhan (Labour)", "https://samadhan.labour.gov.in", "Wage and employment disputes in the central sphere", "work", "Free"),
    ("EPFiGMS", "https://epfigms.gov.in", "Provident fund grievances", "work", "Free"),
    ("SHe-Box", "https://shebox.wcd.gov.in", "Sexual harassment at work complaints", "work", "Free"),
    ("NALSA legal aid", "https://nalsa.gov.in", "Apply for a free advocate, or call 15100", "courts", "Free if eligible"),
    ("eCourts Services", "https://services.ecourts.gov.in", "Check case status, orders and hearing dates", "courts", "Free"),
    ("CPGRAMS", "https://pgportal.gov.in", "Complaints about any government department", "government", "Free"),
    ("RTI Online", "https://rtionline.gov.in", "Request information from central public authorities", "government", "₹10, free for BPL"),
    ("NCW complaint", "https://ncwapps.nic.in", "Complaints to the National Commission for Women", "safety", "Free"))

STATES = ("Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana", "Himachal Pradesh",
          "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha",
          "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
          "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
          "Ladakh", "Lakshadweep", "Puducherry")

CITY_STATE = {"mumbai": "Maharashtra", "pune": "Maharashtra", "nagpur": "Maharashtra", "thane": "Maharashtra", "nashik": "Maharashtra", "bengaluru": "Karnataka",
              "bangalore": "Karnataka", "mysuru": "Karnataka", "mysore": "Karnataka", "mangaluru": "Karnataka", "chennai": "Tamil Nadu", "coimbatore": "Tamil Nadu",
              "madurai": "Tamil Nadu", "hyderabad": "Telangana", "warangal": "Telangana", "kolkata": "West Bengal", "howrah": "West Bengal", "siliguri": "West Bengal",
              "durgapur": "West Bengal", "new delhi": "Delhi", "delhi": "Delhi", "noida": "Uttar Pradesh", "ghaziabad": "Uttar Pradesh", "lucknow": "Uttar Pradesh",
              "kanpur": "Uttar Pradesh", "varanasi": "Uttar Pradesh", "agra": "Uttar Pradesh", "gurugram": "Haryana", "gurgaon": "Haryana", "faridabad": "Haryana",
              "ahmedabad": "Gujarat", "surat": "Gujarat", "vadodara": "Gujarat", "rajkot": "Gujarat", "jaipur": "Rajasthan", "jodhpur": "Rajasthan", "udaipur": "Rajasthan",
              "kota": "Rajasthan", "patna": "Bihar", "ranchi": "Jharkhand", "jamshedpur": "Jharkhand", "bhopal": "Madhya Pradesh", "indore": "Madhya Pradesh",
              "raipur": "Chhattisgarh", "bhubaneswar": "Odisha", "cuttack": "Odisha", "guwahati": "Assam", "kochi": "Kerala", "thiruvananthapuram": "Kerala",
              "kozhikode": "Kerala", "visakhapatnam": "Andhra Pradesh", "vijayawada": "Andhra Pradesh", "ludhiana": "Punjab", "amritsar": "Punjab",
              "mohali": "Punjab", "dehradun": "Uttarakhand", "shimla": "Himachal Pradesh", "panaji": "Goa", "srinagar": "Jammu and Kashmir", "jammu": "Jammu and Kashmir",
              "agartala": "Tripura", "shillong": "Meghalaya", "imphal": "Manipur", "दिल्ली": "Delhi", "मुंबई": "Maharashtra", "কলকাতা": "West Bengal"}
