import io
import zipfile

import pymupdf
import pytest
from conftest import STORY, register
from PIL import Image


def png(color="red"):
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), color).save(buf, "PNG")
    return buf.getvalue()


def upload(client, case_id, name="receipt.png", data=None, **form):
    return client.post(f"/api/cases/{case_id}/evidence", files={"file": (name, data or png(), "application/x-anything")}, data=form)


def test_health_and_headers(client):
    r = client.get("/health")
    assert r.json() == {"status": "ok"}
    r = client.get("/api/meta")
    assert "script-src 'self'" in r.headers["content-security-policy"] and r.headers["x-content-type-options"] == "nosniff"
    assert client.get("/api/nothing").status_code == 404


def test_full_case_journey(client, case):
    cid = case["id"]
    assert case["category"] == "tenancy" and case["facts"]["amount"] == 50000 and case["facts"]["respondent"] == "Rajesh Kumar"
    assert case["facts"]["answers"]["vacated"] == "Yes"  # already said in the story
    assert case["rights"] and case["routes"][0]["recommended"] and case["deadlines"][0]["due_on"] == "2029-06-05"

    r = client.patch(f"/api/cases/{cid}/facts", json={"claimant": "Asha Rao", "answers": {"agreement": "Yes", "bogus": "x"}, "incident_date": "2026-07-01"}).json()
    assert r["facts"]["claimant"] == "Asha Rao" and "bogus" not in r["facts"]["answers"] and r["deadlines"][0]["due_on"] == "2029-07-01"

    r = client.post(f"/api/cases/{cid}/route", json={"route_id": "notice_settle"}).json()
    assert r["route_id"] == "notice_settle" and len(r["steps"]) == 3
    before = r["readiness"]

    text = b"UPI receipt. Paid to Rajesh Kumar Rs. 45,000 on 1 June 2025. UTR 1234"
    r = upload(client, cid, "upi.txt", text, note="Deposit", latitude="18.5", longitude="73.8")
    assert r.status_code == 201, r.text
    added = r.json()["added"]
    assert added["kind"] == "payment" and added["findings"]["amounts"] == [45000]
    assert "₹45,000" in r.json()["case"]["claimcheck"]["conflicts"][0]
    assert r.json()["case"]["readiness"] > before
    assert upload(client, cid, "again.txt", text).status_code == 409
    got = client.get(f"/api/cases/{cid}/evidence/{added['id']}/file")
    assert got.content == text and got.headers["content-disposition"].startswith("attachment")
    assert client.get(f"/api/cases/{cid}/evidence/{added['id']}/manifest.pdf").content[:4] == b"%PDF"

    r = client.post(f"/api/cases/{cid}/documents", json={"kind": "legal_notice", "sender_address": "12 MG Road, Pune"}).json()
    doc = r["added"]
    assert "Rajesh Kumar" in doc["body"] and "₹50,000" in doc["body"] and "12 MG Road" in doc["body"] and doc["gaps"]
    client.patch(f"/api/cases/{cid}/documents/{doc['id']}", json={"body": "SHORT NOTICE\nPay me."})
    page = pymupdf.open(stream=client.get(f"/api/cases/{cid}/documents/{doc['id']}/pdf").content, filetype="pdf")[0].get_text()
    assert "Pay me." in page

    notice = next(s for s in r["case"]["steps"] if s["action"] == "document:legal_notice")
    r = client.patch(f"/api/cases/{cid}/steps/{notice['id']}", json={"done": True}).json()
    assert any("answer your notice" in d["title"] for d in r["deadlines"]) and r["steps_done"] == 1
    client.patch(f"/api/cases/{cid}/facts", json={"city": "Mumbai"})
    assert any("answer your notice" in d["title"] for d in client.get(f"/api/cases/{cid}").json()["deadlines"])

    assert upload(client, cid, "photo.png").status_code == 201
    assert len(pymupdf.open(stream=client.get(f"/api/cases/{cid}/casefile.pdf").content, filetype="pdf")) >= 2
    assert client.get(f"/api/cases/{cid}/calendar.ics").text.startswith("BEGIN:VCALENDAR")
    assert client.post(f"/api/cases/{cid}/ask", json={"question": "What about my deposit?"}).json()["source"] == "guide"

    r = client.patch(f"/api/cases/{cid}/status", json={"status": "resolved", "outcome": "Got it back"}).json()
    assert r["status"] == "resolved" and r["next_action"]["title"] == "This case is resolved"
    assert client.delete(f"/api/cases/{cid}").json() == {"ok": True}
    assert client.get(f"/api/cases/{cid}").status_code == 404
    from app.db import SessionLocal
    from app.models import Blob, Deadline, Evidence
    with SessionLocal() as db:
        assert (db.query(Blob).count(), db.query(Evidence).count(), db.query(Deadline).count()) == (0, 0, 0)


def test_changing_category_resets_route(client, case):
    cid = case["id"]
    client.post(f"/api/cases/{cid}/route", json={"route_id": "lok_adalat"})
    r = client.patch(f"/api/cases/{cid}/facts", json={"category": "consumer"}).json()
    assert r["category"] == "consumer" and r["route_id"] is None and r["steps"] == []
    assert client.patch(f"/api/cases/{cid}/facts", json={"category": "zzz"}).status_code == 422
    assert client.post(f"/api/cases/{cid}/route", json={"route_id": "rera"}).status_code == 422


def test_other_people_cannot_reach_a_case(client, make_client, case):
    cid, stranger = case["id"], make_client()
    register(stranger, "eve@example.com")
    item = upload(client, cid).json()["added"]["id"]
    for method, path in (("get", ""), ("get", "/casefile.pdf"), ("get", f"/evidence/{item}/file"), ("get", "/shares"), ("get", "/calendar.ics"), ("delete", ""), ("delete", f"/evidence/{item}")):
        assert getattr(stranger, method)(f"/api/cases/{cid}{path}").status_code == 404, path
    for path, body in (("/facts", {"city": "X"}), ("/status", {"status": "resolved"})):
        assert stranger.patch(f"/api/cases/{cid}{path}", json=body).status_code == 404
    # A file from one case cannot be read through another case
    own = stranger.post("/api/cases", json={"story": STORY}).json()["id"]
    assert stranger.get(f"/api/cases/{own}/evidence/{item}/file").status_code == 404


def test_trusted_person_links(client, make_client, case):
    cid = case["id"]
    view = client.post(f"/api/cases/{cid}/shares", json={"label": "Sister", "role": "view"}).json()["url"].split("#")[1].split(".")[1]
    helper = client.post(f"/api/cases/{cid}/shares", json={"label": "Mother", "role": "help"}).json()["url"].split("#")[1].split(".")[1]
    guest = make_client()
    look, help_ = {"x-share-token": view}, {"x-share-token": helper}
    assert guest.get(f"/api/cases/{cid}", headers=look).json()["role"] == "view"
    assert guest.post(f"/api/cases/{cid}/notes", json={"text": "hi"}, headers=look).status_code == 403
    assert guest.post(f"/api/cases/{cid}/notes", json={"text": "hi"}, headers=help_).status_code == 201
    r = guest.post(f"/api/cases/{cid}/evidence", files={"file": ("a.png", png())}, headers=help_)
    assert r.json()["added"]["added_by"] == "Mother"
    for path in ("", f"/evidence/{r.json()['added']['id']}"):
        assert guest.delete(f"/api/cases/{cid}{path}", headers=help_).status_code == 403
    assert guest.get(f"/api/cases/{cid}/shares", headers=help_).status_code == 403
    shares = client.get(f"/api/cases/{cid}/shares").json()["shares"]
    client.delete(f"/api/cases/{cid}/shares/{shares[0]['id']}")
    assert guest.get(f"/api/cases/{cid}", headers=look).status_code == 404
    other = guest.post("/api/cases", json={"story": STORY}).json()["id"]
    assert make_client().get(f"/api/cases/{other}", headers=help_).status_code == 404


@pytest.mark.parametrize("name,data,code", [("x.html", b"<script>", 415), ("x.svg", b"<svg/>", 415), ("x.exe", b"MZ", 415), ("empty.pdf", b"", 422)])
def test_bad_uploads(client, case, name, data, code):
    r = client.post(f"/api/cases/{case['id']}/evidence", files={"file": (name, data)})
    assert r.status_code == code


def test_damaged_files_and_odd_names_are_survivable(client, case):
    for name in ("broken.pdf", "broken.jpg", "broken.docx", "../../etc/passwd.txt", "रसीद \"x\"\r\n.txt"):
        r = upload(client, case["id"], name, b"not really " + name.encode())
        assert r.status_code == 201, r.text
        saved = r.json()["added"]
        assert "/" not in saved["filename"] and "\n" not in saved["filename"]
        assert client.get(f"/api/cases/{case['id']}/evidence/{saved['id']}/file").status_code == 200
    assert client.get(f"/api/cases/{case['id']}/casefile.pdf").status_code == 200


def test_upload_size_limit(client, case):
    assert upload(client, case["id"], "big.txt", b"x" * (15 * 1024 * 1024 + 1)).status_code == 413


def test_guest_work_moves_into_account(client, make_client, case):
    register(client)
    assert [c["id"] for c in client.get("/api/cases").json()["cases"]] == [case["id"]]
    phone = make_client()
    second = phone.post("/api/cases", json={"story": STORY}).json()["id"]
    assert phone.post("/api/auth/login", json={"email": "ASHA@example.com", "password": "long-password-1"}).status_code == 200
    assert {c["id"] for c in phone.get("/api/cases").json()["cases"]} == {case["id"], second}


def test_account_security(client, make_client):
    register(client)
    assert make_client().post("/api/auth/register", json={"email": "asha@example.com", "password": "another-pass-1"}).status_code == 409
    assert make_client().post("/api/auth/register", json={"email": "b@example.com", "password": "short"}).status_code == 422
    other = make_client()
    codes = [other.post("/api/auth/login", json={"email": "asha@example.com", "password": "wrong"}).status_code for _ in range(9)]
    assert codes[0] == 401 and codes[-1] == 429
    second = make_client()
    second.post("/api/auth/login", json={"email": "asha@example.com", "password": "long-password-1"})
    assert client.post("/api/auth/password", json={"current": "nope", "new": "new-password-22"}).status_code == 403
    assert client.post("/api/auth/password", json={"current": "long-password-1", "new": "new-password-22"}).status_code == 200
    assert client.get("/api/auth/me").json()["signed_in"]
    assert not second.get("/api/auth/me").json()["signed_in"]  # other devices are signed out


def test_password_reset_is_single_use(client, make_client, monkeypatch):
    register(client)
    assert client.post("/api/auth/forgot", json={"email": "asha@example.com"}).status_code == 503  # honest when email is off
    from app.config import get_settings
    from app.services import mailer
    sent = []
    monkeypatch.setattr(get_settings(), "sendgrid_api_key", "k")
    monkeypatch.setattr(get_settings(), "sendgrid_from_email", "a@b.co")
    monkeypatch.setattr(mailer, "send", lambda to, subject, text: sent.append(text) or True)
    anyone = make_client()
    assert anyone.post("/api/auth/forgot", json={"email": "nobody@example.com"}).status_code == 200 and not sent
    anyone.post("/api/auth/forgot", json={"email": "asha@example.com"})
    token = sent[0].split("#reset=")[1].split()[0]
    assert anyone.post("/api/auth/reset", json={"token": token, "password": "brand-new-pass"}).status_code == 200
    assert anyone.post("/api/auth/reset", json={"token": token, "password": "brand-new-pass2"}).status_code == 400
    assert make_client().post("/api/auth/login", json={"email": "asha@example.com", "password": "brand-new-pass"}).status_code == 200


def test_export_and_delete_account(client, case):
    upload(client, case["id"])
    register(client)
    zf = zipfile.ZipFile(io.BytesIO(client.get("/api/auth/export").content))
    assert "jurispath-data.json" in zf.namelist() and any(n.endswith("receipt.png") for n in zf.namelist())
    assert client.post("/api/auth/delete", json={"password": "wrong"}).status_code == 403
    assert client.post("/api/auth/delete", json={"password": "long-password-1"}).status_code == 200
    from app.db import SessionLocal
    from app.models import Blob, Case, User
    with SessionLocal() as db:
        assert (db.query(Blob).count(), db.query(Case).count(), db.query(User).filter(User.email != "admin@example.com").count()) == (0, 0, 0)


def test_cross_site_posts_are_blocked(client):
    assert client.post("/api/auth/logout", headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/auth/logout", headers={"origin": "http://testserver"}).status_code == 200


def test_data_is_encrypted_at_rest(client, case):
    upload(client, case["id"], "secret.txt", b"needle-in-file")
    from sqlalchemy import text

    from app.db import engine
    with engine.connect() as c:
        story = bytes(c.execute(text("select story from cases")).scalar())
        blob = bytes(c.execute(text("select data from blobs")).scalar())
    assert b"landlord" not in story and b"needle" not in blob


def test_law_memory_and_dates(client, make_client):
    text = b"Warranty card for fridge. Date of purchase 1 January 2027. This warranty is valid till 31 December 2028 for all parts."
    r = client.post("/api/memory", files={"file": ("w.txt", text)}, data={"title": "Fridge", "doc_type": "warranty"}).json()
    assert "2028-12-31" in [d["due_on"] for d in r["suggested"]] and r["dates"] == []
    r = client.post("/api/dates", json={"title": "Warranty ends", "due_on": "2028-12-31", "memory_id": r["id"], "lead_days": 30}).json()
    item, day = r["items"][0], r["dates"][0]
    assert item["dates"][0]["id"] == day["id"]
    stranger = make_client()
    stranger.post("/api/cases", json={"story": STORY})
    assert stranger.get(f"/api/memory/{item['id']}/file").status_code == 404 and stranger.patch(f"/api/dates/{day['id']}", json={"done": True}).status_code == 404
    assert client.patch(f"/api/dates/{day['id']}", json={"done": True}).json()["dates"][0]["done"]
    assert client.delete(f"/api/memory/{item['id']}").json() == {"items": [], "dates": []}


def test_reminder_emails_once_a_day(client, monkeypatch):
    from datetime import date, timedelta

    from app.config import get_settings
    from app.services import mailer, reminders
    register(client)
    client.post("/api/dates", json={"title": "Reply due", "due_on": str(date.today() + timedelta(days=3))})
    client.post("/api/dates", json={"title": "Far away", "due_on": str(date.today() + timedelta(days=50))})
    sent = []
    monkeypatch.setattr(get_settings(), "sendgrid_api_key", "k")
    monkeypatch.setattr(get_settings(), "sendgrid_from_email", "a@b.co")
    monkeypatch.setattr(mailer, "send", lambda to, subject, text: sent.append(text) or True)
    assert reminders.send_due() == 1 and reminders.send_due() == 0
    assert "Reply due" in sent[0] and "Far away" not in sent[0]
    reminders.clean_up()
    assert len(client.get("/api/memory").json()["dates"]) == 2


def _hearing(client, case_id, answers):
    s = client.post("/api/court/sessions", json={"case_id": case_id, "language": "en"}).json()
    assert s["kind"] == "tenancy" and s["turns"][0]["who"] == "judge"
    for text in answers:
        r = client.post(f"/api/court/sessions/{s['id']}/answer", json={"text": text})
        if r.json()["ended"]:
            break
    assert r.json()["ended"] and client.post(f"/api/court/sessions/{s['id']}/answer", json={"text": "x"}).status_code == 409
    return client.post(f"/api/court/sessions/{s['id']}/feedback").json()["feedback"]


def test_court_session(client, case):
    good = _hearing(client, case["id"], ["I paid Rs 50,000 on 5 June 2026 to the respondent as deposit.", "Here is the receipt and the bank statement for that payment.", "I moved out on 1 May 2026 and gave back the keys that day.",
                                         "The photos show that the flat was clean and nothing was broken.", "I sent a notice on 10 May 2026 and have the postal receipt.", "Please order a full refund with interest and costs.", "Thank you."])
    assert good["overall"] > 75
    assert client.get("/api/court/sessions").json()["sessions"][0]["overall"] == good["overall"]
    parrot = _hearing(client, case["id"], ["I paid Rs 50,000 on 5 June 2026. Here is the receipt. Please order a refund."] * 7)
    assert parrot["overall"] < 50 and "same answer" in parrot["improve"][0]


def _open(client, **body):
    r = client.post("/api/court/sessions", json={"summary": "My phone was snatched near the market on 5 May 2026.", **body})
    assert r.status_code == 201, r.text
    return r.json()


def test_court_changes_with_case_and_city(client, case):
    for kind, room, lawyer in (("consumer", "consumer", None), ("criminal", "criminal", "Defence lawyer"), ("accused", "criminal", "Public Prosecutor"), ("employment", "labour", None), ("sensitive", "closed", None), ("cheque", "criminal", None)):
        s = _open(client, kind=kind, city="Kolkata")
        assert s["room"] == room and s["place"] == {"city": "Kolkata", "state": "West Bengal", "look": "calcutta"}, kind
        assert lawyer is None or s["lawyer"] == lawyer
        assert all("city" not in t for t in s["turns"])
        assert client.get(f"/api/court/sessions/{s['id']}").json()["place"]["look"] == "calcutta"  # kept after leaving
    assert "advocate" in _open(client, kind="accused")["note"]
    assert _open(client, kind="criminal", city="Smallville <b>")["place"]["look"] == "general"
    assert _open(client, kind="criminal", language="hi")["turns"][0]["text"] != _open(client, kind="criminal")["turns"][0]["text"]
    mine = _open(client, case_id=case["id"], kind="")
    assert mine["kind"] == "tenancy" and mine["room"] == "civil"
    assert _open(client, case_id=case["id"], kind="", city="Jaipur")["place"]["look"] == "rajput"
    assert client.post("/api/court/sessions", json={"summary": "A long enough summary of it.", "kind": "moon"}).status_code == 422


def test_advocate_flow(client, make_client, case):
    lawyer, admin = make_client(), make_client()
    register(lawyer, "adv@example.com", name="Adv Mehta")
    form = {"full_name": "Meera Mehta", "enrolment_no": "mah/1234/2015", "bar_council": "Bar Council of Maharashtra and Goa", "state": "Maharashtra", "city": "Pune", "areas": ["tenancy"], "declaration": True}
    assert make_client().post("/api/advocates/apply", json=form).status_code == 401
    pid = lawyer.post("/api/advocates/apply", json=form).json()["id"]
    assert client.get("/api/advocates").json()["total"] == 0  # not listed until checked
    assert lawyer.get("/api/admin/stats").status_code == 404
    admin.post("/api/auth/login", json={"email": "admin@example.com", "password": "admin-password-1"})
    admin.patch(f"/api/admin/advocates/{pid}", json={"status": "verified"})
    assert client.get("/api/advocates?state=Maharashtra&area=tenancy").json()["advocates"][0]["full_name"] == "Meera Mehta"
    req = client.post(f"/api/advocates/{pid}/requests", json={"message": "Please help with my deposit", "contact": "9876543210", "case_id": case["id"]}).json()
    seen = lawyer.get("/api/advocates/me").json()["requests"][0]
    assert "9876543210" not in str(seen) and seen["case_id"] is None
    assert lawyer.get(f"/api/cases/{case['id']}").status_code == 404
    assert client.patch(f"/api/advocates/requests/{req['id']}", json={"status": "accepted"}).status_code == 403
    assert lawyer.patch(f"/api/advocates/requests/{req['id']}", json={"status": "accepted", "reply": "Call me"}).json()["contact"] == "9876543210"
    assert lawyer.get(f"/api/cases/{case['id']}").json()["role"] == "view"
    client.patch(f"/api/advocates/requests/{req['id']}", json={"status": "closed"})
    assert lawyer.get(f"/api/cases/{case['id']}").status_code == 404
    assert lawyer.patch(f"/api/advocates/requests/{req['id']}", json={"status": "accepted"}).status_code == 409
    lawyer.post("/api/advocates/apply", json={**form, "city": "Mumbai"})  # edits need checking again
    assert client.get("/api/advocates").json()["total"] == 0
    assert admin.get("/api/admin/stats").json()["cases"] == 1


def test_sos_is_honest_about_delivery(client, make_client, monkeypatch):
    client.post("/api/sos/contacts", json={"name": "Ma", "phone": "98765 43210", "email": "ma@example.com"})
    r = client.post("/api/sos/contacts", json={"name": "Bhai", "phone": "+91 9876543211"}).json()
    assert r["contacts"][0]["phone"] == "+919876543210"
    assert make_client().get("/api/sos/contacts").json()["contacts"] == []
    r = client.post("/api/sos/trigger", json={"latitude": 18.5, "longitude": 73.8}).json()
    assert r["sent"] == 0 and [x["email"] for x in r["results"]] == ["off", "no_email"] and "18.5" in r["message"]
    from app.config import get_settings
    from app.services import mailer
    monkeypatch.setattr(get_settings(), "sendgrid_api_key", "k")
    monkeypatch.setattr(get_settings(), "sendgrid_from_email", "a@b.co")
    monkeypatch.setattr(mailer, "send", lambda *a: True)
    assert client.post("/api/sos/trigger", json={}).json()["sent"] == 1
    assert client.post("/api/sos/contacts", json={"name": "x", "phone": "abc"}).status_code == 422


def test_private_space(client, make_client):
    assert client.post("/api/space/new", json={"pin": "111111"}).status_code == 422
    made = client.post("/api/space/new", json={"pin": "739201"}).json()
    assert not client.cookies  # nothing links this to a person
    h = {"x-vault-token": made["token"]}
    client.post("/api/space/items", files={"file": ("photo.png", png())}, data={"note": "kitchen"}, headers=h)
    r = client.post("/api/space/notes", json={"title": "Diary", "text": "On Monday he hit me"}, headers=h).json()
    assert len(r["items"]) == 2
    from sqlalchemy import text

    from app.db import engine
    with engine.connect() as c:
        assert all(b"kitchen" not in bytes(row[0]) and b"Monday" not in bytes(row[1]) for row in c.execute(text("select meta, data from safe_items")))
        assert made["code"] not in str(c.execute(text("select code_hash from safe_vaults")).all())
    assert client.post("/api/space/open", json={"code": made["code"].lower().replace("-", " "), "pin": "739201"}).json()["role"] == "owner"

    share = client.post("/api/space/grants", json={"label": "NGO", "days": 3}, headers=h).json()
    helper = {"x-vault-token": make_client().post("/api/space/open", json={"code": share["code"]}).json()["token"]}
    seen = client.get("/api/space", headers=helper).json()
    assert seen["role"] == "helper" and len(seen["items"]) == 2 and seen["grants"] == []
    assert client.get(f"/api/space/items/{seen['items'][0]['id']}", headers=helper).content == b"On Monday he hit me"
    for call in (lambda: client.delete(f"/api/space/items/{seen['items'][0]['id']}", headers=helper), lambda: client.delete("/api/space", headers=helper),
                 lambda: client.post("/api/space/grants", json={"label": "x"}, headers=helper)):
        assert call().status_code == 403
    client.post("/api/space/requests", json={"text": "Please add the hospital paper"}, headers=helper)
    asked = client.get("/api/space", headers=h).json()["requests"][0]
    assert asked["from"] == "NGO" and client.patch(f"/api/space/requests/{asked['id']}", headers=h).json()["requests"][0]["done"]
    client.delete(f"/api/space/grants/{share['grants'][0]['id']}", headers=h)
    assert client.get("/api/space", headers=helper).status_code == 401

    names = zipfile.ZipFile(io.BytesIO(client.get("/api/space/export", headers=h).content)).namelist()
    assert "00-index.txt" in names and len(names) == 3
    assert client.delete("/api/space", headers=h).json() == {"ok": True}
    assert client.get("/api/space", headers=h).status_code == 401


def test_private_space_locks_after_wrong_pins(client):
    code = client.post("/api/space/new", json={"pin": "739201"}).json()["code"]
    assert [client.post("/api/space/open", json={"code": code, "pin": "000001"}).status_code for _ in range(5)] == [401] * 5
    assert client.post("/api/space/open", json={"code": code, "pin": "739201"}).status_code == 423


def test_health_bridge(client):
    r = client.post("/api/space/health", json={"signs": ["bruises", "choking", "nope"]}).json()
    assert r["urgent"] and [i["id"] for i in r["items"]] == ["bruises", "choking"]


def test_tools(client):
    assert client.post("/api/tools/scam", data={"text": "digital arrest by CBI"}).json()["level"] == "high"
    assert client.post("/api/tools/scam", data={"text": ""}).status_code == 422
    assert client.post("/api/tools/lens", data={"text": "The tenant pays the landlord. Deposit is non-refundable in all cases for the tenant, with no exceptions at all."}).json()["type"] == "rental"
    assert client.post("/api/tools/roi", json={"category": "consumer", "amount": 40000}).json()["worth_it"]
    r = client.post("/api/tools/provenance/seal", json={"filename": "a.jpg", "sha256": "a" * 64, "size": 5}).json()
    assert r["pdf"] and client.post("/api/tools/provenance/check", json={"sha256": "a" * 64, "seal": r["seal"]}).json()["valid"]
    assert client.post("/api/voice/speak", json={"text": "hi"}).status_code == 503


def test_errors_never_echo_input(client):
    r = client.post("/api/auth/register", json={"email": "x@example.com", "password": "hunter2"})
    assert r.status_code == 422 and "hunter2" not in r.text


def test_ai_failure_falls_back(client, monkeypatch):
    import httpx

    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "openrouter_api_key", "k")

    def broken(*a, **k):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(httpx.Client, "post", broken)
    from app.services import facts
    f = facts.extract(STORY)
    assert f["method"] == "rules" and f["amount"] == 50000


def test_ai_request_shape_and_model_fallback(monkeypatch):
    import httpx

    from app.config import get_settings
    from app.services import ai
    monkeypatch.setattr(get_settings(), "openrouter_api_key", "k")
    calls = []

    def reply(self, url, headers=None, json=None):
        calls.append(json)
        ok = len(calls) > 1
        return httpx.Response(200 if ok else 429, json={"choices": [{"message": {"content": '```json\n{"a": "[PHONE_1]"}\n```'}}]} if ok else {}, request=httpx.Request("POST", "http://x"))
    monkeypatch.setattr(httpx.Client, "post", reply)
    assert ai.ask_json("sys", "call 9876543210") == {"a": "9876543210"}
    assert calls[0]["model"] != calls[1]["model"] and "9876543210" not in str(calls)


def test_translate(client, monkeypatch):
    from app.services import ai
    body = {"items": ["Return of your deposit", "Call 15100"], "language": "hi"}
    assert client.post("/api/tools/translate", json=body).status_code == 503
    monkeypatch.setattr(ai, "ask_json", lambda *a, **k: {"items": ["जमा राशि की वापसी", "15100 पर कॉल करें"]})
    assert client.post("/api/tools/translate", json=body).json()["items"][1].startswith("15100")
    monkeypatch.setattr(ai, "ask_json", lambda *a, **k: {"items": ["one"]})
    assert client.post("/api/tools/translate", json=body).status_code == 502


@pytest.mark.parametrize("question,expected", [("What if he ignores my notice?", "Silence"), ("How much will it cost?", "Usual costs"), ("How long will it take?", "Usual times"), ("Do I need a lawyer?", "15100"),
                                               ("Will I win?", "Nobody can"), ("Which papers do I need?", "Add these"), ("Tell me about the moon", "do not have a written answer")])
def test_common_questions_are_answered_without_ai(client, case, question, expected):
    assert expected in client.post(f"/api/cases/{case['id']}/ask", json={"question": question}).json()["answer"]


def test_visitor_address_comes_only_from_a_trusted_header(monkeypatch):
    from starlette.requests import Request

    from app.config import get_settings
    from app.deps import client_ip
    request = Request({"type": "http", "headers": [(b"x-real-ip", b"203.0.113.9"), (b"x-forwarded-for", b"6.6.6.6, 203.0.113.9")], "client": ("10.0.0.1", 1)})
    assert client_ip(request) == "10.0.0.1"  # anyone can send these headers, so they are ignored by default
    for name in ("x-real-ip", "x-forwarded-for"):
        monkeypatch.setattr(get_settings(), "client_ip_header", name)
        assert client_ip(request) == "203.0.113.9"


def test_nyaya_helps_from_the_first_question(client):
    for language in ("en", "hi", "bn"):
        for kind in ("consumer", "accused"):
            assert _open(client, kind=kind, language=language)["turns"][0]["tip"]


def test_court_reacts_and_remembers_how_nervous(client):
    s = _open(client, kind="consumer", nervous=5)
    assert s["nervous"] == {"before": 5, "after": None} and "nervous" not in s["turns"][0]
    url = f"/api/court/sessions/{s['id']}"
    say = lambda text: client.post(f"{url}/answer", json={"text": text}).json()["turns"][-1]["text"]  # noqa: E731
    assert "5 May 2026" in say("I bought it on 5 May 2026 from the shop.")
    assert "₹32,000" in say("I paid Rs 32,000 in cash that day.")
    assert client.post(f"{url}/nervous", json={"level": 2}).status_code == 409  # only after the hearing
    client.post(f"{url}/feedback")
    assert client.post(f"{url}/nervous", json={"level": 9}).status_code == 422
    assert client.post(f"{url}/nervous", json={"level": 2}).json()["nervous"] == {"before": 5, "after": 2}
    assert client.get(url).json()["feedback"]["overall"] is not None
