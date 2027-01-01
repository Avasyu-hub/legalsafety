from datetime import date

import pytest

from app.services import ai, deadlines, documents, facts, insights, lens, provenance, roi, scam
from app.services.kb import CATEGORIES
from app.services.textparse import add_months, find_amounts, find_dates, find_place, inr


@pytest.mark.parametrize("text,expected", [
    ("I paid Rs. 50,000", [50000]), ("₹1,25,000.50 due", [125000.5]), ("1.5 lakh and 20k", [150000, 20000]), ("२ लाख रुपये", [200000]),
    ("৫০ হাজার টাকা", [50000]), ("5000 rupees", [5000]), ("flat 402, 3 rooms, call 9876543210", []), ("2 crore", [2e7]), ("I am 25 years old", []), ("bill no 4567", [])])
def test_amounts(text, expected):
    assert find_amounts(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("on 5 June 2026", date(2026, 6, 5)), ("05/06/2026", date(2026, 6, 5)), ("June 5th, 2026", date(2026, 6, 5)), ("2026-06-05", date(2026, 6, 5)),
    ("२ जून 2026", date(2026, 6, 2)), ("10 days ago", date(2026, 11, 30)), ("in March", date(2026, 3, 1)), ("on 20 November", date(2026, 11, 20)), ("31/02/2026", None)])
def test_dates(text, expected):
    found = find_dates(text, today=date(2026, 12, 10))
    assert (found[0][1] if found else None) == expected


def test_money_format_and_months():
    assert [inr(v) for v in (500, 50000, 1234567, 10000000)] == ["₹500", "₹50,000", "₹12,34,567", "₹1,00,00,000"]
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert find_place("I live in Bengaluru") == ("Bengaluru", "Karnataka")


@pytest.mark.parametrize("story,category", [
    ("My landlord will not return my security deposit after I vacated the flat", "tenancy"),
    ("My employer has not paid my salary for three months after I resigned", "employment"),
    ("The mobile I bought is defective and the seller refuses a refund under warranty", "consumer"),
    ("I was cheated of 20000 in a UPI scam by a fake Instagram seller who blocked me", "online_fraud"),
    ("The cheque he gave me bounced with insufficient funds", "cheque_bounce"),
    ("A freelance client owes me money for an unpaid invoice", "money_recovery"),
    ("The builder has delayed possession of my flat under construction, RERA", "property"),
    ("My husband and in-laws beat me for dowry", "domestic_violence"),
    ("Someone is blackmailing me with morphed private photos", "harassment"),
    ("My manager touched me, unwelcome sexual harassment, the internal committee ignored me", "workplace_harassment"),
    ("मेरे मकान मालिक ने किराये की जमा राशि वापस नहीं की", "tenancy"), ("আমার বেতন দেয়নি, চাকরি থেকে বের করে দিয়েছে", "employment"), ("mera makan malik deposit wapas nahi kar raha", "tenancy"),
    ("I have a question about something", "other")])
def test_categories(story, category):
    assert facts.from_rules(story)["category"] == category


def test_every_category_produces_a_complete_plan():
    for key, cat in CATEGORIES.items():
        f = {"category": key, "amount": 40000.0, "incident_date": "2026-06-05", "state": "Delhi", "answers": {}, "events": [], "summary": "x"}
        for answer in ("", "Yes", "No", "Not sure"):
            f["answers"] = {q.id: answer for q in cat.questions if q.type == "choice" and "Yes" in q.options}
            assert insights.rights(f), key
            routes = insights.routes(f)
            assert routes and all(r["steps"] for r in routes), key
            assert sum(r["recommended"] for r in routes) == 1
            deadlines.for_facts(f)
        for kind in documents.available(f):
            _, body = documents.draft(kind, f, "Something happened on Monday. It was bad.", [], {})
            assert "None" not in body.replace("'None'", "") and "{" not in body, (key, kind)


def test_step_actions_point_to_available_documents():
    for key, cat in CATEGORIES.items():
        for forum in cat.forums:
            for step in forum.steps:
                if step.action.startswith("document:"):
                    assert step.action.split(":")[1] in documents.available({"category": key}), (key, forum.id, step.title)


def test_ranking_follows_facts():
    fraud = {"category": "online_fraud", "answers": {}}
    assert insights.routes(fraud)[0]["id"] == "cybercrime"
    builder = {"category": "property", "answers": {"is_builder": "Yes"}}
    assert insights.routes(builder)[0]["id"] == "rera"
    assert "rera" not in [r["id"] for r in insights.routes({"category": "property", "answers": {"is_builder": "No"}})]
    assert "msme" not in [r["id"] for r in insights.routes({"category": "money_recovery", "answers": {}})]


def test_deadline_rules():
    f = {"category": "cheque_bounce", "answers": {"memo_date": "2026-12-01"}}
    assert [d["due_on"] for d in deadlines.for_facts(f)] == [date(2026, 12, 31)]
    f["answers"]["notice_date"] = "2026-12-20"
    assert [d["due_on"] for d in deadlines.for_facts(f)] == [date(2027, 1, 4), date(2027, 2, 4)]
    assert deadlines.for_facts({"category": "consumer", "incident_date": "2026-02-28", "answers": {}})[0]["due_on"] == date(2028, 2, 28)
    assert deadlines.for_facts({"category": "workplace_harassment", "answers": {"last_incident": "2026-11-30"}})[0]["due_on"] == date(2027, 2, 28)


def test_contract_dates():
    text = "This agreement commences from 1 January 2027 for a period of 11 months.\nThe warranty expires on 15/03/2028."
    found = {d["due_on"]: d["title"] for d in deadlines.for_document(text, today=date(2026, 12, 31))}
    assert found["2027-11-30"] == "Ends or expires" and found["2028-03-15"] == "Ends or expires"


@pytest.mark.parametrize("text,level", [
    ("Dear customer your SBI KYC has expired, account blocked today. Update at http://sbi-kyc-update.xyz/login urgently", "high"),
    ("This is CBI officer. You are under digital arrest, stay on Skype", "high"),
    ("You have won a lottery of 25 lakh. Pay registration fee to claim your prize", "high"),
    ("Scan this QR code and enter your PIN to receive the refund", "high"),
    ("482910 is your OTP for HDFC Bank. Do not share it with anyone.", "low"),
    ("Hi, lunch at 2 tomorrow? I sent my resume.pdf", "low"), ("Track your parcel at https://www.amazon.in/orders", "low"),
    ("http://amazon.in.track-order.top/pay", "high")])
def test_scam_levels(text, level):
    assert scam.check(text)["level"] == level


def test_scam_official_domains_are_not_flagged():
    for url in ("onlinesbi.sbi", "https://retail.onlinesbi.sbi/login", "www.hdfcbank.com", "cybercrime.gov.in"):
        assert not any(link["points"] for link in scam.check_links(url))
    assert scam.check_links("https://uidai.gov.in.verify.site/x")[0]["points"] >= 50


def test_contract_review():
    text = ("RENT AGREEMENT between Landlord and Tenant. Monthly rent is Rs 20,000.\nThe security deposit is non-refundable at the\nsole discretion of the Landlord. "
            "The Landlord may terminate this agreement at any time without notice. The Tenant shall keep the flat clean.")
    result = lens.analyse(text)
    ids = {f["id"] for f in result["findings"]}
    assert result["type"] == "rental" and {"deposit_forfeit", "one_sided_exit"} <= ids and "entry" not in ids
    assert all(f["quote"].replace(" ", "") in text.replace("\n", "").replace(" ", "") for f in result["findings"])
    assert result["message"].startswith("Hello")


def test_fair_contract_scores_low():
    text = ("This rent agreement is between the landlord and the tenant. Rent of Rs 20,000 is payable on or before the 5th of every month. The deposit of Rs 40,000 will be refunded in full on "
            "the day of handover, after deducting proven damage with bills. Either party may end this agreement with 30 days' written notice. The landlord pays for structural repairs. A signed inventory of fittings is attached.")
    assert lens.analyse(text)["level"] == "low"


def test_roi():
    small = roi.calculate("tenancy", 5000, "Delhi", "some", "complex", 10000, True, 1000)
    assert next(r for r in small["routes"] if r["id"] == "civil")["verdict"] == "poor"
    assert [roi.consumer_fee(v) for v in (500_000, 500_001, 2_000_000, 200_000_000)] == [0, 200, 400, 7500]


def test_provenance_seal_detects_changes():
    value = provenance.seal("a" * 64, 10, "2026-12-31 10:00:00")
    assert provenance.check("a" * 64, value)["valid"]
    for bad in (value.replace(".10.", ".11."), value.replace("2026", "2025"), value[:-1] + ("0" if value[-1] != "0" else "1"), "JP1", "x"):
        assert not provenance.check("a" * 64, bad)["valid"]
    assert not provenance.check("b" * 64, value)["valid"]


def test_private_details_are_removed_before_ai_and_restored():
    mapping: dict = {}
    text = "Call 9876543210 or +91 98765 43211, asha@example.com, PAN ABCDE1234F, Aadhaar 1234 5678 9012, card 4111 1111 1111 1111, paid Rs 50000"
    out = ai.redact(text, mapping)
    for secret in ("98765", "asha@", "ABCDE1234F", "5678", "4111"):
        assert secret not in out
    assert "50000" in out and ai.restore(out, mapping) == text


def test_ai_cannot_invent_figures(monkeypatch):
    monkeypatch.setattr(ai, "ask_json", lambda *a, **k: {"category": "tenancy", "amount": 999999, "incident_date": "2020-01-01", "respondent": "Rajesh", "state": "Atlantis", "events": "bad"})
    f = facts.extract("My landlord Rajesh kept my deposit of Rs 50,000 since 5 June 2026 in Pune", "en")
    assert (f["amount"], f["incident_date"], f["state"], f["method"]) == (50000, "2026-06-05", "Maharashtra", "ai")
    monkeypatch.setattr(ai, "ask_json", lambda *a, **k: {"facts": ["I paid Rs 90,000 on 1 January 2019."]})
    _, body = documents.draft("legal_notice", f, "I paid Rs 50,000. He kept it.", [], {})
    assert "90,000" not in body and "1. I paid Rs 50,000." in body


def test_ai_quotes_must_exist_in_contract(monkeypatch):
    monkeypatch.setattr(ai, "ask_json", lambda *a, **k: {"summary": "ok", "risks": [{"quote": "the tenant must paint the roof every single week", "title": "Fake"}, {"quote": "Tenant shall repaint the flat every six months", "title": "Repaint", "severity": 9}]})
    r = lens.analyse("Rent agreement with landlord. The Tenant shall repaint the flat every six months at own cost. " * 2)
    assert [f["title"] for f in r["findings"] if f["source"] == "ai"] == ["Repaint"]


def test_every_place_has_a_courtroom():
    """Each state has a look, each look is drawn, and each city offered on the page is known."""
    import re
    from pathlib import Path

    from app.services import court
    from app.services.kb import STATES
    js = Path("app/static/js")
    drawn = set(re.findall(r"^  (\w+): \{ about", (js / "court3d/looks.js").read_text(), re.M))
    assert set(court.LOOKS) | {"general"} == drawn
    assert {s for states in court.LOOKS.values() for s in states} <= set(STATES)
    assert court.place("Shimla")["look"] == "hills" and court.place("  noida ")["look"] == "delhi" and court.place("")["look"] == "general"
    offered = re.findall(r'"([^"]+)"', re.search(r"const CITIES = \[(.*?)\]", (js / "court.js").read_text()).group(1))
    assert len(offered) > 40 and not [c for c in offered if not court.place(c)["state"]]
    kinds = set(re.findall(r'\["(\w+)", "', re.search(r"const KINDS = \[(.*?)\];", (js / "court.js").read_text()).group(1)))
    assert kinds == set(court.TYPES)
    vendor = (js.parent / "vendor/three.js").read_text()
    used = {n for f in (js / "court3d").glob("*.js") for n in re.findall(r"\bT\.([A-Z]\w+)", f.read_text())}
    exported = vendor[vendor.rindex("export{"):]
    assert not [n for n in used if not re.search(rf"\b{n}\b", exported)]


@pytest.mark.parametrize("kind,who,language,answers,part", [
    ("money", "judge", "en", ["You are a liar"], "respect"), ("money", "lawyer", "en", ["I do not remember the day"], "do not remember"), ("accused", "lawyer", "en", ["I want to stay silent"], "your right"),
    ("money", "judge", "en", ["He took my money away.", "he took my money away"], "already"), ("money", "judge", "hi", ["मैंने 5 मई 2026 को पैसे दिए"], "5 May 2026"), ("money", "judge", "bn", ["আমার কাছে রসিদ আছে স্যার"], "প্রমাণ"),
    ("money", "lawyer", "en", ["Yes"], "short"), ("sensitive", "lawyer", "en", ["Yes"], "All right"), ("money", "judge", "en", ["He said he would come back to me"], "All right")])
def test_court_reaction(kind, who, language, answers, part):
    from app.services import court
    assert part in court.reaction(kind, who, language, answers)


def test_accused_is_not_marked_down_for_silence():
    from app.services import court
    result = court.feedback("accused", "en", "", [{"who": "judge", "text": "Where were you?"}, {"who": "you", "text": "I want to stay silent and ask for my advocate."}])
    assert result["overall"] >= 80 and not {"Clear dates", "Evidence"} & {m["label"] for m in result["marks"]}
