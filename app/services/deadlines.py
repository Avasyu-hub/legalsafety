"""Legal time limits worked out from the facts, plus dates found inside documents."""
from __future__ import annotations

import re
from datetime import date, timedelta

from app.services.kb import CATEGORIES, no, parse_iso, yes
from app.services.textparse import add_months, find_dates, nice, split_sentences


def _working_days(day: date, count: int) -> date:
    while count:
        day += timedelta(days=1)
        count -= day.weekday() < 5
    return day


def for_facts(facts: dict) -> list[dict]:
    """[{rule, title, due_on, basis, lead_days}] - every one traceable to a stated date and a law."""
    out: list[dict] = []
    answers = facts.get("answers") or {}
    incident = parse_iso(facts.get("incident_date"))

    def add(rule: str, title: str, due: date, basis: str, lead: int) -> None:
        out.append({"rule": rule, "title": title, "due_on": due, "basis": basis, "lead_days": lead})

    for rule in CATEGORIES[facts["category"]].rules:
        if rule == "consumer_2y" and incident:
            add(rule, "Last date to file a consumer complaint", add_months(incident, 24), f"2 years from {nice(incident)} (Consumer Protection Act 2019, s.69).", 60)
        elif rule == "money_3y" and incident:
            add(rule, "Last date to file a claim for the money", add_months(incident, 36), f"3 years from {nice(incident)} ({'Code on Wages 2019, s.45' if facts['category'] == 'employment' else 'Limitation Act 1963'}).", 90)
        elif rule == "fraud_bank_3d" and incident and not yes(facts, "bank_told") and not yes(facts, "authorised"):
            add(rule, "Report the payment to your bank", _working_days(incident, 3), "For unauthorised payments, telling the bank within 3 working days can bring your liability to zero (RBI customer liability rules).", 3)
        elif rule == "rbi_30d" and (told := parse_iso(answers.get("bank_date"))):
            add(rule, "Bank's 30 days are over: you can go to the RBI Ombudsman", told + timedelta(days=30), f"30 days from your written complaint on {nice(told)} (RBI Integrated Ombudsman Scheme 2026).", 3)
        elif rule == "posh_3m" and (last := parse_iso(answers.get("last_incident")) or incident):
            add(rule, "File your Internal Committee complaint", add_months(last, 3), f"3 months from the last incident on {nice(last)} (POSH Act 2013, s.9). The Committee may allow 3 more months for good reason.", 30)
        elif rule == "property" and incident and no(facts, "in_possession"):
            add(rule, "Quick possession suit under s.6", add_months(incident, 6), f"6 months from losing possession on {nice(incident)} (Specific Relief Act 1963, s.6).", 45)
        elif rule == "cheque":
            memo, served = parse_iso(answers.get("memo_date")), parse_iso(answers.get("notice_date"))
            if served:
                pay_by = served + timedelta(days=15)
                add("cheque_pay", "Last day for them to pay after your notice", pay_by, f"15 days from receiving the notice on {nice(served)} (NI Act 1881, s.138).", 2)
                add("cheque_file", "Last date to file the s.138 complaint", add_months(pay_by, 1), "One month after the 15-day payment period ends (NI Act 1881, s.142).", 15)
            elif memo:
                add("cheque_notice", "Send the cheque bounce notice", memo + timedelta(days=30), f"30 days from the bank's memo on {nice(memo)} (NI Act 1881, s.138).", 20)
    return out


_CUES = (
    (r"terminat|expir|valid (?:till|until|up to)|end(?:s|ing)? on|up ?to and including", "Ends or expires"), (r"renew", "Renewal date"),
    (r"warranty|guarantee", "Warranty date"), (r"due|pay(?:able|ment)|instal?ment|premium", "Payment due"),
    (r"hearing|appear|next date", "Hearing or appearance"), (r"notice|respon[ds]|reply", "Reply or notice date"),
    (r"possession|handover|vacat", "Possession or handover"), (r"last date|deadline|before", "Last date"))


def for_document(text: str, today: date | None = None) -> list[dict]:
    """Future dates in a document, labelled by the words around them, plus agreement end dates we can calculate."""
    today = today or date.today()
    found: dict[date, dict] = {}
    for sentence in split_sentences(text):
        for _, day, raw in find_dates(sentence, today):
            if today <= day <= date(today.year + 15, 12, 31) and re.search(r"\d{4}", raw) and day not in found:
                label = next((name for cue, name in _CUES if re.search(cue, sentence, re.I)), "Date mentioned")
                found[day] = {"title": label, "due_on": day.isoformat(), "basis": sentence[:220]}
    start = re.search(r"(?:commenc\w+|start\w*|effective|with effect|w\.e\.f\.?|from)[^.\n]{0,40}", text, re.I)
    term = re.search(r"(?:period|term|tenure|duration|warranty)[^.\n]{0,30}?(\d{1,2})\s*(?:\([a-z\- ]+\)\s*)?(month|year)s?", text, re.I)
    if start and term:
        dates = find_dates(text[start.start():start.end() + 40], today)
        if dates:
            end = add_months(dates[0][1], int(term[1]) * (12 if term[2].lower() == "year" else 1)) - timedelta(days=1)
            if end >= today and end not in found:
                found[end] = {"title": "Ends or expires", "due_on": end.isoformat(), "basis": f"Worked out: {term[1]} {term[2]}(s) from {nice(dates[0][1])}."}
    return [found[k] for k in sorted(found)][:12]


def ics(items: list) -> str:
    """Calendar file so reminders also live in the person's own calendar."""
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n").replace("\r", "")

    def fold(line: str) -> str:
        raw, out = line.encode(), []
        while len(raw) > 73:
            cut = 73
            while raw[cut] & 0xC0 == 0x80:
                cut -= 1
            out.append(raw[:cut])
            raw = raw[cut:]
        return b"\r\n ".join([*out, raw]).decode()
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//JurisPath//Deadlines//EN", "CALSCALE:GREGORIAN"]
    for d in items:
        lines += ["BEGIN:VEVENT", f"UID:{d.id}@jurispath", f"DTSTAMP:{date.today():%Y%m%d}T000000Z", f"DTSTART;VALUE=DATE:{d.due_on:%Y%m%d}",
                  f"SUMMARY:{esc(d.title)}", f"DESCRIPTION:{esc(d.basis)}", "BEGIN:VALARM", "ACTION:DISPLAY",
                  f"DESCRIPTION:{esc(d.title)}", f"TRIGGER:-P{max(d.lead_days, 1)}D", "END:VALARM", "END:VEVENT"]
    return "\r\n".join(fold(line) for line in [*lines, "END:VCALENDAR"]) + "\r\n"
