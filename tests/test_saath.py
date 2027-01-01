import json

import pytest
from conftest import register
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal, engine
from app.models import Case, SaathBlock, SaathEntry, SaathGroup, SaathKey, SaathMessage, User
from app.services import mailer, saath

PHONE = "98300 12345"
STORY = "My landlord Rajesh Kumar in Pune has not returned my security deposit of Rs. {} since 5 June 2026. {}"
CARD = {"name": "Asha Rao", "contact": "asha@example.com", "place": "Pune", "amount": 20000, "date": "2026-06-05", "text": "He kept my deposit."}


@pytest.fixture
def person(make_client):
    count = 0

    def make(amount=20000, story="", **details):
        nonlocal count
        count += 1
        client = make_client()
        register(client, f"p{count}@example.com", name=f"Real Name {count}")
        client.cid = client.post("/api/cases", json={"story": STORY.format(amount, story)}).json()["id"]
        client.url = f"/api/saath/{client.cid}"
        if details:
            r = client.post(f"{client.url}/join", json={**details, "honest": True})
            assert r.status_code == 201, r.text
        return client
    return make


def agree(client, *people, **card):
    r = client.put(f"{client.url}/card", json={**CARD, **card, "share_with": [p["id"] for p in people]})
    assert r.status_code == 200, r.text
    return r.json()


def look(client):
    return client.get(client.url).json()


# --- The details people type ---------------------------------------------------------------------

@pytest.mark.parametrize("kind,raw,value", [
    ("phone", "+91 98300-12345", "9830012345"), ("phone", "098300 12345", "9830012345"), ("phone", "९८३०० १२३४५", "9830012345"), ("phone", "022 2345 6789", "2223456789"), ("phone", "1800 123 4567", "18001234567"),
    ("phone", "1930", None), ("phone", "0000000000", None), ("phone", "call him", None), ("upi", " Rajesh.K@okSBI ", "rajesh.k@oksbi"), ("upi", "me@gmail.com", None), ("upi", "rajesh", None),
    ("gst", "27aapfu0939f1zv", "27AAPFU0939F1ZV"), ("gst", "27AAPFU0939F1ZX", None), ("gst", "27AAPFU0939", None)])
def test_details_are_cleaned(kind, raw, value):
    assert saath.clean(kind, raw) == value


def test_details_are_found_in_text():
    found = saath.find_details("Call +91 98300 12345 or pay rajesh.k@oksbi. GSTIN 27AAPFU0939F1ZV. Mail me@gmail.com, UTR 123498300123456, order 98300123456789.")
    assert sorted(found) == [("gst", "27AAPFU0939F1ZV"), ("phone", "9830012345"), ("upi", "rajesh.k@oksbi")]


# --- Matching ------------------------------------------------------------------------------------

def test_two_people_find_each_other_but_see_no_names(person):
    a = person(20000, phone=PHONE)
    assert look(a)["people"] == []
    b = person(35000, phone="+919830012345")
    for me in (a, b):
        r = look(me)
        other = r["people"][0]
        assert len(r["people"]) == 1 and other["matched"] == ["phone number"] and other["card"] is None and r["together"] is None
        # Nothing that could tell a wrongdoer who complained
        said = json.dumps(r["people"])
        assert not any(word in said for word in ("Real Name", "example.com", "Pune", "35000", "20000", "Rajesh", "tenancy"))
    assert next(c for c in a.get("/api/cases").json()["cases"])["saath"] == {"others": 1, "asking": 0, "unread": 0}
    assert any("one more person" in e["text"] for e in a.get(f"/api/cases/{a.cid}").json()["events"])


def test_different_details_can_prove_the_same_person(person):
    a = person(phone="9830012345")
    b = person(upi="9830012345-2@ybl")  # a UPI ID made from the phone number
    assert len(look(a)["people"]) == len(look(b)["people"]) == 1
    c, d = person(gst="27AAPFU0939F1ZV"), person(gst=_gst("29AAPFU0939F1Z"))  # same business, another state
    assert look(c)["people"][0]["matched"] == look(d)["people"][0]["matched"] == ["GST number"]
    assert len(look(a)["people"]) == 1


def _gst(first):
    return next(first + c for c in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ" if saath.clean("gst", first + c))


def test_a_newcomer_can_link_two_people_who_wait_alone(person):
    a, b = person(phone=PHONE), person(upi="rajesh@oksbi")
    assert look(a)["people"] == look(b)["people"] == []
    person(phone=PHONE, upi="rajesh@oksbi")
    r = look(a)
    assert len(r["people"]) == 2 and sorted(p["matched"] for p in r["people"]) == [[], ["phone number"]]
    aliases = {look(x)["alias"] for x in (a, b)}
    assert len(aliases) == 2
    with SessionLocal() as db:
        assert db.query(SaathGroup).count() == 1


def test_groups_that_already_talk_are_not_merged(person):
    a, _b = person(phone=PHONE), person(phone=PHONE)
    x, _y = person(upi="rajesh@oksbi"), person(upi="rajesh@oksbi")
    a.post(f"{a.url}/messages", json={"text": "secret plan"})
    spy = person(phone=PHONE, upi="rajesh@oksbi")
    r = look(spy)
    assert r["elsewhere"] == 2 and len(r["people"]) == 2
    assert len(look(x)["people"]) == 1 and "secret plan" not in json.dumps(look(x))


def test_nobody_matches_themselves(person):
    a = person(phone=PHONE)
    second = a.post("/api/cases", json={"story": STORY.format(100, "")}).json()["id"]
    assert a.post(f"/api/saath/{second}/join", json={"phone": PHONE, "honest": True}).status_code == 409
    assert a.post(f"{a.url}/join", json={"phone": PHONE, "honest": True}).status_code == 409


def test_suggestions_come_from_story_and_proof(person):
    a = person(story="His number is 98300 12345.")
    a.post(f"/api/cases/{a.cid}/evidence", files={"file": ("pay.txt", b"Paid to rajesh.k@oksbi Rs 20,000")})
    r = look(a)
    assert {(s["kind"], s["value"], s["from"]) for s in r["suggestions"]} == {("phone", "9830012345", "your story"), ("upi", "rajesh.k@oksbi", "pay.txt")}


# --- Agreement -----------------------------------------------------------------------------------

def test_names_open_only_when_both_agree(person):
    a, b = person(phone=PHONE), person(phone=PHONE)
    b_seen, a_seen = look(a)["people"][0], look(b)["people"][0]
    file_id = a.post(f"/api/cases/{a.cid}/evidence", files={"file": ("receipt.txt", b"Deposit receipt")}).json()["added"]["id"]
    private = a.post(f"/api/cases/{a.cid}/evidence", files={"file": ("diary.txt", b"Private diary")}).json()["added"]["id"]
    r = agree(a, b_seen, files=[file_id, "not-mine"])
    assert r["people"][0]["i_agreed"] and r["people"][0]["card"] is None
    r = look(b)["people"][0]
    assert r["they_agreed"] and r["card"] is None and "Asha" not in json.dumps(r)
    assert b.get(f"{b.url}/people/{a_seen['id']}/files/{file_id}").status_code == 404
    assert b.post(f"{b.url}/joint").status_code == 409

    r = agree(b, a_seen, name="Vikram Shah", contact="98111 22334", amount=35000, date="2026-03-01")
    assert r["people"][0]["card"]["name"] == "Asha Rao" and r["together"] == {"people": 2, "amount": 55000}
    assert [f["filename"] for f in r["people"][0]["card"]["files"]] == ["receipt.txt"]
    assert b.get(f"{b.url}/people/{a_seen['id']}/files/{file_id}").content == b"Deposit receipt"
    assert b.get(f"{b.url}/people/{a_seen['id']}/files/{private}").status_code == 404

    r = a.post(f"{a.url}/joint").json()
    body = r["added"]["body"]
    assert r["added"]["title"] == "Joint demand notice" and "₹55,000" in body and "Vikram Shah" in body and "receipt.txt" not in body  # a notice does not show the other side what proof we hold
    assert body.index("1 March 2026: Vikram") < body.index("5 June 2026: Asha") and r["added"]["gaps"]
    assert a.get(f"/api/cases/{a.cid}/documents/{r['added']['id']}/pdf").content[:4] == b"%PDF"

    a.delete(f"{a.url}/people/{b_seen['id']}")
    assert look(b)["people"][0]["card"] is None and look(b)["together"] is None
    assert b.get(f"{b.url}/people/{a_seen['id']}/files/{file_id}").status_code == 404


def test_someone_who_joins_later_sees_nothing_until_agreed(person):
    a, b = person(phone=PHONE), person(phone=PHONE)
    agree(a, look(a)["people"][0])
    agree(b, look(b)["people"][0], name="Vikram Shah")
    late = person(phone=PHONE)
    agree(late, *look(late)["people"], name="Not A Victim")  # agrees to everyone, but nobody has agreed to them
    r = look(late)
    assert len(r["people"]) == 2 and all(p["card"] is None for p in r["people"]) and "Asha" not in json.dumps(r) and "Vikram" not in json.dumps(r)
    assert late.post(f"{late.url}/joint").status_code == 409


@pytest.mark.parametrize("story,title,words", [
    ("I bought a fridge online from CoolMart and they refuse a refund of Rs 32,000 for the defective product.", "Joint consumer complaint", ("35(1)(a)", "Brigade Enterprises", "Complainants")),
    ("My employer Zeta Infotech has not paid my salary of Rs 80,000. I resigned in November 2026.", "Joint wage claim", ("45(5)", "single application")),
    ("I was cheated by an online scam. I paid Rs 9,000 by UPI to a fraud caller for a fake job.", "Joint police complaint", ("2026 INSC 25", "1930"))])
def test_joint_paper_fits_the_problem(make_client, story, title, words):
    clients = []
    for i in range(2):
        c = make_client()
        register(c, f"j{i}@example.com")
        cid = c.post("/api/cases", json={"story": story}).json()["id"]
        c.url = f"/api/saath/{cid}"
        c.file = c.post(f"/api/cases/{cid}/evidence", files={"file": ("bill.txt", b"Bill")}).json()["added"]["id"]
        assert c.post(f"{c.url}/join", json={"phone": PHONE, "honest": True}).status_code == 201
        clients.append(c)
    a, b = clients
    agree(a, look(a)["people"][0], files=[a.file])
    agree(b, look(b)["people"][0], name="Vikram Shah")
    doc = a.post(f"{a.url}/joint").json()["added"]
    assert doc["title"] == title and all(w in doc["body"] for w in words) and "₹40,000" in doc["body"] and "Asha Rao: bill.txt" in doc["body"]


# --- Talking, leaving, reporting -----------------------------------------------------------------

def test_messages_use_numbers_until_both_agree(person):
    a, b = person(phone=PHONE), person(phone=PHONE)
    b.post(f"{b.url}/messages", json={"text": "Did he say the walls were damaged?"})
    assert a.get("/api/cases").json()["cases"][0]["saath"]["unread"] == 1
    m = look(a)["messages"][0]
    assert m["from"] == "Person 2" and not m["mine"] and m["text"].startswith("Did he")
    assert a.get("/api/cases").json()["cases"][0]["saath"]["unread"] == 0
    alone = person(phone="98300 99999")
    assert alone.post(f"{alone.url}/messages", json={"text": "hi"}).status_code == 409


def test_leaving_removes_everything(person):
    a, b = person(phone=PHONE), person(phone=PHONE)
    a.post(f"{a.url}/messages", json={"text": "hello"})
    agree(a, look(a)["people"][0])
    assert a.delete(a.url).json() == {"ok": True}
    assert look(b)["people"] == [] and look(b)["messages"] == [] and not look(a)["joined"]
    c = person(phone=PHONE)  # a number is never reused, so nobody is mistaken for someone who left
    assert look(c)["alias"] == "Person 3"
    b.delete(f"/api/cases/{b.cid}")
    c.post("/api/auth/delete", json={"password": "long-password-1"})
    with SessionLocal() as db:
        assert [db.query(t).count() for t in (SaathEntry, SaathKey, SaathGroup, SaathMessage)] == [0, 0, 0, 0]


def test_reports_reach_admin_who_can_remove(person, make_client):
    a, b = person(phone=PHONE), person(phone=PHONE)
    agree(a, look(a)["people"][0])
    r = a.post(f"{a.url}/people/{look(a)['people'][0]['id']}/report", json={"reason": "I think this is the landlord himself."})
    assert r.status_code == 201 and not r.json()["people"][0]["i_agreed"]  # reporting also stops sharing
    assert a.get("/api/admin/reports").status_code == 404
    admin = make_client()
    admin.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-password-1"})
    item = admin.get("/api/admin/reports").json()["reports"][0]
    assert item["email"] == "p2@example.com" and "landlord himself" in item["reason"]
    assert admin.post(f"/api/admin/reports/{item['id']}", json={"action": "remove"}).json() == {"reports": []}
    assert look(a)["people"] == []
    assert b.post(f"{b.url}/join", json={"phone": PHONE, "honest": True}).status_code == 403
    with SessionLocal() as db:
        assert db.query(SaathBlock).count() == 1 and db.query(Case).filter_by(id=b.cid).count() == 1  # their case is untouched


# --- Who may take part ---------------------------------------------------------------------------

def test_access_rules(person, make_client, case, client):
    url = f"/api/saath/{case['id']}"
    assert client.get(url).json()["signed_in"] is False
    assert client.post(f"{url}/join", json={"phone": PHONE, "honest": True}).status_code == 401  # guests cannot join
    a, b = person(phone=PHONE), person(phone=PHONE)
    share = a.post(f"/api/cases/{a.cid}/shares", json={"label": "Sister", "role": "help"}).json()["url"].split("#")[1].split(".")[1]
    guest, headers = make_client(), {"x-share-token": share}
    assert guest.get(a.url, headers=headers).status_code in (401, 403)
    assert guest.get(f"/api/cases/{a.cid}", headers=headers).json()["saath"] is None
    stranger = person()
    for method, path in (("get", ""), ("delete", ""), ("post", "/joint")):
        assert getattr(stranger, method)(a.url + path).status_code == 404
    apart = person(phone="98300 88888")
    outsider = look(b)["people"][0]["id"]
    assert apart.put(f"{apart.url}/card", json={**CARD, "share_with": [outsider]}).status_code == 404
    for body in ({"honest": True}, {"phone": PHONE}, {"phone": "12", "honest": True}):
        assert stranger.post(f"{stranger.url}/join", json=body).status_code == 422


def test_not_used_for_violence_or_harassment(person):
    a, b = person(phone=PHONE), person(phone=PHONE)
    a.patch(f"/api/cases/{a.cid}/facts", json={"category": "domestic_violence"})
    assert a.get(a.url).status_code == 404 and look(b)["people"] == []
    assert a.get(f"/api/cases/{a.cid}").json()["saath_ok"] is False


def test_cannot_be_used_to_look_people_up(person):
    a = person()
    for i in range(6):
        assert a.post(f"{a.url}/join", json={"phone": f"98300 1234{i}", "honest": True}).status_code == 201
        a.delete(a.url)
    assert a.post(f"{a.url}/join", json={"phone": "98300 12349", "honest": True}).status_code == 429


def test_numbers_are_not_in_the_database(person):
    a = person(phone=PHONE, upi="rajesh@oksbi")
    agree(a)
    with engine.connect() as db:
        for table in ("saath_keys", "saath_entries"):
            stored = str([[bytes(v) if isinstance(v, memoryview) else v for v in row] for row in db.execute(text(f"SELECT * FROM {table}"))])
            assert "9830012345" not in stored and "rajesh" not in stored and "Asha" not in stored


def test_email_must_be_confirmed_when_email_is_on(person, monkeypatch):
    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, body: sent.append((to, subject, body)) or True)
    a, b = person(), person()
    monkeypatch.setattr(get_settings(), "sendgrid_api_key", "k")
    monkeypatch.setattr(get_settings(), "sendgrid_from_email", "x@example.com")
    assert look(a)["confirm_email"] is True
    assert a.post(f"{a.url}/join", json={"phone": PHONE, "honest": True}).status_code == 403
    for c in (a, b):
        c.post("/api/auth/confirm/send")
        assert c.post("/api/auth/confirm", json={"token": sent[-1][2].split("#confirm=")[1].split()[0]}).json() == {"ok": True}
        assert c.post(f"{c.url}/join", json={"phone": PHONE, "honest": True}).status_code == 201
    assert look(a)["people"][0]["email_checked"] is True
    to, subject, body = sent[-1]  # the first person hears about the match, in words that give nothing away
    assert to == "p1@example.com" and not any(w in (subject + body).lower() for w in ("landlord", "matched", "rajesh", "deposit", "person"))
    assert a.post("/api/auth/confirm", json={"token": "x"}).status_code == 400
    with SessionLocal() as db:
        assert db.query(User).count() == 3


def test_export_includes_my_part_only(person):
    import io
    import zipfile
    a, b = person(phone=PHONE), person(phone=PHONE)
    a.post(f"{a.url}/messages", json={"text": "mine"})
    b.post(f"{b.url}/messages", json={"text": "theirs"})
    data = json.loads(zipfile.ZipFile(io.BytesIO(a.get("/api/auth/export").content)).read("jurispath-data.json"))["cases"][0]["saath"]
    assert data["details"] == ["98•••••345"] and [m["text"] for m in data["my_messages"]] == ["mine"]
