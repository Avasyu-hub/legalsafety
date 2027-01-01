"""Cases: story in, then rights, routes, evidence, documents, dates and sharing."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.crypto import hash_token, new_token, sha256
from app.db import get_db
from app.deps import MEDIA_TYPES, CaseAccess, case_access, current_user, file_response, limit, optional_user, read_upload
from app.models import Case, CaseShare, Deadline, Document, Evidence, Step, User, now
from app.services import ai, documents, extract, facts, insights, pdf, provenance, saath, store
from app.services import deadlines as deadline_service
from app.services.kb import CATEGORIES, EVIDENCE_KINDS, STATES, parse_iso
from app.services.textparse import find_amounts, find_dates

router = APIRouter(prefix="/api/cases", tags=["cases"])


# --- Views ---------------------------------------------------------------------------------------

def deadline_view(d: Deadline) -> dict:
    return {"id": d.id, "title": d.title, "due_on": d.due_on.isoformat(), "days_left": (d.due_on - date.today()).days, "basis": d.basis,
            "calculated": d.source.startswith("rule:"), "done": d.done, "case_id": d.case_id, "memory_id": d.memory_id}


def _deadlines(db: Session, case: Case) -> list[Deadline]:
    return db.query(Deadline).filter_by(case_id=case.id).order_by(Deadline.done, Deadline.due_on).all()


def evidence_view(e: Evidence) -> dict:
    return {"id": e.id, "filename": e.filename, "mime": e.mime, "size": e.size, "kind": e.kind, "kind_label": EVIDENCE_KINDS.get(e.kind, e.kind), "note": e.note, "sha256": e.sha256,
            "matches_device": None if not e.device_sha256 else e.device_sha256 == e.sha256, "findings": e.findings, "has_text": bool(e.text), "excerpt": e.text[:400],
            "location": [e.latitude, e.longitude] if e.latitude is not None else None, "added_by": e.added_by, "created_at": e.created_at.isoformat() + "Z"}


def document_view(d: Document) -> dict:
    return {"id": d.id, "kind": d.kind, "title": d.title, "body": d.body, "gaps": documents.gaps(d.body), "updated_at": d.updated_at.isoformat() + "Z"}


def summary_view(db: Session, case: Case) -> dict:
    dates = _deadlines(db, case)
    check = insights.claimcheck(case.facts, case.evidence)
    ready = insights.readiness(case.facts, check, case.documents, case.steps, bool(case.route_id))
    upcoming = next((d for d in dates if not d.done), None)
    done = sum(s.done_at is not None for s in case.steps)
    return {"id": case.id, "category": case.category, "label": CATEGORIES[case.category].label, "icon": CATEGORIES[case.category].icon, "status": case.status, "outcome": case.outcome,
            "summary": case.facts.get("summary") or case.story[:160], "respondent": case.facts.get("respondent"), "amount": case.facts.get("amount"),
            "readiness": ready["percent"], "steps_done": done, "steps_total": len(case.steps), "next_deadline": deadline_view(upcoming) if upcoming else None,
            "next_action": insights.next_action(case, case.facts, check, dates), "updated_at": case.updated_at.isoformat() + "Z", "created_at": case.created_at.isoformat() + "Z",
            "quiet_days": (now() - case.updated_at).days, "city": case.facts.get("city") or case.facts.get("state") or "", "saath_ok": get_settings().saath_enabled and saath.allowed(case)}


def full_view(db: Session, access: CaseAccess, preference: str = "balanced") -> dict:
    case = access.case
    cat, dates = CATEGORIES[case.category], _deadlines(db, case)
    check = insights.claimcheck(case.facts, case.evidence)
    route = next((f for f in cat.forums if f.id == case.route_id), None)
    data = summary_view(db, case)
    data.update({
        "role": access.role, "actor": access.actor, "saath": saath.badge(db, case) if access.role == "owner" else None, "story": case.story, "facts": case.facts, "language": case.language, "sensitive": cat.sensitive,
        "completeness": facts.completeness(case.facts), "rights": insights.rights(case.facts), "routes": insights.routes(case.facts, preference),
        "route_id": case.route_id, "route_name": route.name if route else None,
        "steps": [{"id": s.id, "title": s.title, "detail": s.detail, "duration": s.duration, "link": s.link, "action": s.action, "done": s.done_at is not None, "done_at": s.done_at.isoformat() + "Z" if s.done_at else None} for s in case.steps],
        "claimcheck": check, "ready": insights.readiness(case.facts, check, case.documents, case.steps, bool(case.route_id)),
        "confidence": insights.confidence(case.facts, check, dates), "deadlines": [deadline_view(d) for d in dates],
        "evidence": [evidence_view(e) for e in case.evidence], "documents": [document_view(d) for d in case.documents],
        "document_types": [{"kind": k, "title": documents.TYPES[k].title, "about": documents.TYPES[k].about, "to_role": documents.TYPES[k].to_role} for k in documents.available(case.facts)],
        "events": [{"id": e.id, "kind": e.kind, "text": e.text, "created_at": e.created_at.isoformat() + "Z"} for e in reversed(case.events)]})
    return data


def _touch(db: Session, case: Case) -> None:
    case.updated_at = now()
    db.commit()
    db.expire(case)


# --- Cases ---------------------------------------------------------------------------------------

class NewCase(BaseModel):
    story: str = Field(min_length=20, max_length=12000)
    language: str = Field(default="auto", max_length=10)


@router.post("", status_code=201, dependencies=[limit("case", 20, 3600)])
def create(body: NewCase, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if db.query(Case).filter_by(user_id=user.id).count() >= 50:
        raise HTTPException(409, "You have reached 50 cases. Please delete one you no longer need.")
    story = body.story.strip()
    if len(story) < 20:
        raise HTTPException(422, "Please tell us a little more: what happened, when, and with whom.")
    found = facts.extract(story, body.language)
    if not found.get("claimant") and user.name:
        found["claimant"] = user.name
    case = Case(user_id=user.id, category=found["category"], story=story, facts=found, language=found["language"])
    db.add(case)
    db.flush()
    store.log_event(db, case, "system", "Case created")
    store.sync_deadlines(db, case)
    db.commit()
    return {"id": case.id}


@router.get("")
def list_cases(user: User | None = Depends(optional_user), db: Session = Depends(get_db)):
    if user is None:
        return {"cases": []}
    rows = db.query(Case).filter_by(user_id=user.id).order_by(Case.updated_at.desc()).all()
    return {"cases": [{**summary_view(db, c), "saath": saath.badge(db, c)} for c in rows]}


@router.get("/{case_id}")
def get_case(preference: str = "balanced", access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    return full_view(db, access, preference)


class TimelineItem(BaseModel):
    date: str = Field(default="", max_length=10)
    text: str = Field(min_length=1, max_length=400)


class FactsUpdate(BaseModel):
    category: str | None = None
    summary: str | None = Field(default=None, max_length=1000)
    claimant: str | None = Field(default=None, max_length=120)
    respondent: str | None = Field(default=None, max_length=160)
    amount: float | None = Field(default=None, ge=0, le=1e11)
    state: str | None = Field(default=None, max_length=60)
    city: str | None = Field(default=None, max_length=80)
    incident_date: str | None = Field(default=None, max_length=10)
    events: list[TimelineItem] | None = Field(default=None, max_length=40)
    answers: dict[str, str] | None = None


@router.patch("/{case_id}/facts")
def update_facts(body: FactsUpdate, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    given = body.model_dump(exclude_unset=True)
    found = {**case.facts, "sources": dict(case.facts.get("sources") or {})}
    if (category := given.pop("category", None)) and category != case.category:
        if category not in CATEGORIES:
            raise HTTPException(422, "Unknown category.")
        case.category = found["category"] = category
        case.route_id = None
        case.steps.clear()
        found["answers"] = facts.implied_answers(category, case.story)
        store.log_event(db, case, "system", f"Category changed to {CATEGORIES[category].label}")
        if CATEGORIES[category].sensitive:
            saath.leave(db, case.id)  # not used where the other side may be dangerous
    if "state" in given and given["state"] and given["state"] not in STATES:
        raise HTTPException(422, "Please choose a state from the list.")
    if given.get("incident_date") and not parse_iso(given["incident_date"]):
        raise HTTPException(422, "Please enter a valid date.")
    if (answers := given.pop("answers", None)) is not None:
        allowed = {q.id: q for q in CATEGORIES[case.category].questions}
        merged = dict(found.get("answers") or {})
        for key, value in answers.items():
            if key in allowed:
                if allowed[key].type == "date" and value and not parse_iso(value):
                    raise HTTPException(422, "Please enter a valid date.")
                merged[key] = str(value).strip()[:500]
        found["answers"] = merged
    if (events := given.pop("events", None)) is not None:
        found["events"] = sorted(({"date": d.isoformat() if (d := parse_iso(e["date"])) else "", "text": e["text"].strip()} for e in events), key=lambda e: e["date"] or "9999")
    for key, value in given.items():
        found[key] = value.strip() if isinstance(value, str) else (value or None)
        found["sources"][key] = "you"
    case.facts = found
    store.sync_deadlines(db, case)
    _touch(db, case)
    return full_view(db, access)


class StatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|waiting|resolved)$")
    outcome: str = Field(default="", max_length=300)


@router.patch("/{case_id}/status")
def update_status(body: StatusUpdate, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    case.status, case.outcome = body.status, body.outcome.strip()
    label = {"active": "Case reopened", "waiting": "Waiting for the other side", "resolved": "Case resolved"}[body.status]
    store.log_event(db, case, "status", label + (f": {case.outcome}" if case.outcome else ""))
    _touch(db, case)
    return full_view(db, access)


@router.delete("/{case_id}")
def delete(access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    store.delete_case(db, access.require("owner"))
    db.commit()
    return {"ok": True}


# --- Route and steps -----------------------------------------------------------------------------

class RouteChoice(BaseModel):
    route_id: str = Field(max_length=40)


@router.post("/{case_id}/route")
def choose_route(body: RouteChoice, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    route = next((r for r in insights.routes(case.facts) if r["id"] == body.route_id), None)
    if route is None:
        raise HTTPException(422, "That route does not fit this case.")
    done = {s.title: s.done_at for s in case.steps if s.done_at}  # steps shared between routes stay ticked
    case.steps.clear()
    db.flush()
    for i, s in enumerate(route["steps"]):
        db.add(Step(case_id=case.id, position=i, done_at=done.get(s["title"]), **s))
    case.route_id = route["id"]
    store.log_event(db, case, "step", f"Route chosen: {route['name']}")
    _touch(db, case)
    return full_view(db, access)


class StepUpdate(BaseModel):
    done: bool


@router.patch("/{case_id}/steps/{step_id}")
def update_step(step_id: str, body: StepUpdate, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner", "help")
    step = next((s for s in case.steps if s.id == step_id), None)
    if step is None:
        raise HTTPException(404, "Step not found.")
    if body.done != (step.done_at is not None):
        step.done_at = now() if body.done else None
        by = "" if access.role == "owner" else f" (by {access.actor})"
        store.log_event(db, case, "step", ("Done: " if body.done else "Reopened: ") + step.title + by)
        if step.action == "document:legal_notice" and case.category != "cheque_bounce":
            db.query(Deadline).filter_by(case_id=case.id, source="rule:notice_reply").delete()
            if body.done:  # allow a few days for the post
                db.add(Deadline(user_id=case.user_id, case_id=case.id, source="rule:notice_reply", title="Time to answer your notice is over", due_on=date.today() + timedelta(days=18),
                                basis="15 days from delivery, allowing 3 days for the post. Change this if your notice gave a different period.", lead_days=1))
    _touch(db, case)
    return full_view(db, access)


class Note(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


@router.post("/{case_id}/notes", status_code=201)
def add_note(body: Note, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner", "help")
    prefix = "" if access.role == "owner" else f"{access.actor}: "
    store.log_event(db, case, "note", prefix + body.text.strip())
    _touch(db, case)
    return full_view(db, access)


# --- Dates ---------------------------------------------------------------------------------------

class NewDeadline(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    due_on: date
    basis: str = Field(default="", max_length=300)


@router.post("/{case_id}/deadlines", status_code=201)
def add_deadline(body: NewDeadline, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    db.add(Deadline(user_id=case.user_id, case_id=case.id, title=body.title.strip(), due_on=body.due_on, basis=body.basis.strip()))
    store.log_event(db, case, "system", f"Date added: {body.title.strip()}")
    _touch(db, case)
    return full_view(db, access)


@router.get("/{case_id}/calendar.ics")
def calendar(access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    items = [d for d in _deadlines(db, access.case) if not d.done]
    return file_response(deadline_service.ics(items).encode(), "jurispath-dates.ics", "text/calendar")


# --- Evidence ------------------------------------------------------------------------------------

@router.post("/{case_id}/evidence", status_code=201, dependencies=[limit("evidence", 60, 3600)])
def add_evidence(access: CaseAccess = Depends(case_access), db: Session = Depends(get_db), file: UploadFile = File(...),
                 kind: str = Form("auto"), note: str = Form("", max_length=500), device_sha256: str = Form("", max_length=64), captured_at: str = Form("", max_length=40),
                 latitude: float | None = Form(None, ge=-90, le=90), longitude: float | None = Form(None, ge=-180, le=180), allow_ai: bool = Form(False)):
    case = access.require("owner", "help")
    if len(case.evidence) >= 80:
        raise HTTPException(409, "A case can hold up to 80 files.")
    name, mime, data = read_upload(file, MEDIA_TYPES)
    store.check_quota(db, case.user_id, len(data))
    digest = sha256(data)
    if any(e.sha256 == digest for e in case.evidence):
        raise HTTPException(409, "This exact file is already in the case.")
    text, method = extract.extract_text(mime, data, allow_ai=allow_ai)
    guess = kind if kind in EVIDENCE_KINDS else insights.evidence_kind_guess(name, text)
    meta = extract.image_metadata(mime, data)
    findings = {"amounts": list(dict.fromkeys(find_amounts(text)))[:10], "dates": list(dict.fromkeys(d.isoformat() for _, d, _ in find_dates(text)))[:10], "method": method, "meta": meta}
    item = Evidence(case_id=case.id, blob_id=store.save_blob(db, data), filename=name, mime=mime, size=len(data), kind=guess, note=note.strip(), text=text[:60000], findings=findings, sha256=digest,
                    device_sha256=device_sha256.lower(), captured_at=captured_at or meta.get("taken_at", ""), latitude=latitude if latitude is not None else meta.get("latitude"),
                    longitude=longitude if longitude is not None else meta.get("longitude"), added_by=access.actor)
    db.add(item)
    store.log_event(db, case, "evidence", f"Evidence added: {name}" + ("" if access.role == "owner" else f" (by {access.actor})"))
    _touch(db, case)
    return {"added": evidence_view(item), "case": full_view(db, access)}


def _evidence(access: CaseAccess, evidence_id: str) -> Evidence:
    item = next((e for e in access.case.evidence if e.id == evidence_id), None)
    if item is None:
        raise HTTPException(404, "File not found.")
    return item


@router.get("/{case_id}/evidence/{evidence_id}/file")
def get_evidence(evidence_id: str, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    item = _evidence(access, evidence_id)
    return file_response(store.load_blob(db, item.blob_id), item.filename, item.mime, inline=True)


@router.get("/{case_id}/evidence/{evidence_id}/manifest.pdf")
def evidence_manifest(evidence_id: str, access: CaseAccess = Depends(case_access)):
    e = _evidence(access, evidence_id)
    data = provenance.manifest(e.filename, e.sha256, e.size, f"{e.created_at:%Y-%m-%d %H:%M:%S}", mime=e.mime, note=e.note, taken_at=e.captured_at, device=(e.findings.get("meta") or {}).get("device"),
                               location=f"{e.latitude}, {e.longitude}" if e.latitude is not None else "", source="JurisPath evidence vault")
    return file_response(pdf.manifest_pdf(data), f"provenance-{e.sha256[:10]}.pdf", "application/pdf")


class EvidenceUpdate(BaseModel):
    kind: str | None = None
    note: str | None = Field(default=None, max_length=500)


@router.patch("/{case_id}/evidence/{evidence_id}")
def update_evidence(evidence_id: str, body: EvidenceUpdate, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    item = _evidence(access, evidence_id)
    if body.kind is not None:
        if body.kind not in EVIDENCE_KINDS:
            raise HTTPException(422, "Unknown evidence type.")
        item.kind = body.kind
    if body.note is not None:
        item.note = body.note.strip()
    _touch(db, case)
    return full_view(db, access)


@router.delete("/{case_id}/evidence/{evidence_id}")
def delete_evidence(evidence_id: str, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    item = _evidence(access, evidence_id)
    store.drop_blobs(db, [item.blob_id])
    store.log_event(db, case, "evidence", f"Evidence deleted: {item.filename}")
    db.delete(item)
    _touch(db, case)
    return full_view(db, access)


# --- Documents -----------------------------------------------------------------------------------

class NewDocument(BaseModel):
    kind: str = Field(max_length=40)
    sender_name: str = Field(default="", max_length=120)
    sender_address: str = Field(default="", max_length=400)
    sender_contact: str = Field(default="", max_length=200)
    recipient_name: str = Field(default="", max_length=160)
    recipient_address: str = Field(default="", max_length=400)
    days: str = Field(default="15", max_length=3)


@router.post("/{case_id}/documents", status_code=201, dependencies=[limit("document", 40, 3600)])
def create_document(body: NewDocument, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    if body.kind not in documents.available(case.facts):
        raise HTTPException(422, "That document does not fit this case.")
    if len(case.documents) >= 40:
        raise HTTPException(409, "This case already has 40 documents. Please delete some first.")
    details = body.model_dump()
    title, text = documents.draft(body.kind, case.facts, case.story, case.evidence, details)
    doc = Document(case_id=case.id, kind=body.kind, title=title, body=text)
    db.add(doc)
    keep = {k: v for k, v in details.items() if k.startswith("sender_") and v.strip()}
    case.facts = {**case.facts, "sender": {**(case.facts.get("sender") or {}), **keep}}
    store.log_event(db, case, "system", f"Draft created: {title}")
    _touch(db, case)
    return {"added": document_view(doc), "case": full_view(db, access)}


def _document(access: CaseAccess, document_id: str) -> Document:
    doc = next((d for d in access.case.documents if d.id == document_id), None)
    if doc is None:
        raise HTTPException(404, "Document not found.")
    return doc


class DocumentUpdate(BaseModel):
    body: str = Field(min_length=1, max_length=60000)


@router.patch("/{case_id}/documents/{document_id}")
def update_document(document_id: str, body: DocumentUpdate, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    access.require("owner")
    doc = _document(access, document_id)
    doc.body = body.body
    db.commit()
    return document_view(doc)


@router.get("/{case_id}/documents/{document_id}/pdf")
def document_pdf(document_id: str, access: CaseAccess = Depends(case_access)):
    doc = _document(access, document_id)
    return file_response(pdf.document_pdf(doc.title, doc.body), f"{doc.title.lower().replace(' ', '-')}.pdf", "application/pdf")


@router.delete("/{case_id}/documents/{document_id}")
def delete_document(document_id: str, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    db.delete(_document(access, document_id))
    _touch(db, case)
    return full_view(db, access)


@router.get("/{case_id}/casefile.pdf", dependencies=[limit("casefile", 20, 3600)])
def case_file(access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.case
    cat = CATEGORIES[case.category]
    route = next((f.name for f in cat.forums if f.id == case.route_id), "")
    files = [(e, store.load_blob(db, e.blob_id) if e.mime.startswith("image/") or e.mime == "application/pdf" else b"") for e in case.evidence]
    data = pdf.case_file_pdf(case, cat.label, case.facts, insights.claimcheck(case.facts, case.evidence), route, _deadlines(db, case), files)
    return file_response(data, "case-file.pdf", "application/pdf")


# --- Trusted person links ------------------------------------------------------------------------

class NewShare(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    role: str = Field(default="view", pattern="^(view|help)$")
    days: int = Field(default=7, ge=1, le=90)


@router.get("/{case_id}/shares")
def list_shares(access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    rows = db.query(CaseShare).filter(CaseShare.case_id == case.id, CaseShare.expires_at > now()).order_by(CaseShare.created_at)
    return {"shares": [{"id": s.id, "label": s.label, "role": s.role, "expires_at": s.expires_at.isoformat() + "Z", "last_used_at": s.last_used_at.isoformat() + "Z" if s.last_used_at else None} for s in rows]}


@router.post("/{case_id}/shares", status_code=201, dependencies=[limit("share", 20, 3600)])
def create_share(body: NewShare, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case, token = access.require("owner"), new_token(24)
    db.add(CaseShare(case_id=case.id, token_hash=hash_token(token), label=body.label.strip(), role=body.role, expires_at=now() + timedelta(days=body.days)))
    store.log_event(db, case, "system", f"Shared with {body.label.strip()} ({'can add evidence' if body.role == 'help' else 'view only'}, {body.days} days)")
    db.commit()
    # The token sits after '#', so it never reaches server logs or other sites.
    return {"url": f"{get_settings().app_url.rstrip('/')}/shared#{case.id}.{token}", "path": f"/shared#{case.id}.{token}"}


@router.delete("/{case_id}/shares/{share_id}")
def revoke_share(share_id: str, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    db.query(CaseShare).filter_by(id=share_id, case_id=case.id).delete()
    db.commit()
    return {"ok": True}


# --- Ask about this case -------------------------------------------------------------------------

class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


@router.post("/{case_id}/ask", dependencies=[limit("ask", 30, 3600)])
def ask(body: Question, access: CaseAccess = Depends(case_access), db: Session = Depends(get_db)):
    case = access.require("owner")
    rights = insights.rights(case.facts)
    check = insights.claimcheck(case.facts, case.evidence)
    step = insights.next_action(case, case.facts, check, _deadlines(db, case))
    guide = "\n".join(f"- {r['title']} ({r['law']}): {r['text']} [{r['status']}]" for r in rights)
    routes = "\n".join(f"- {r['name']}: {r['about']} Cost: {r['cost_note']}. Time: {r['time_note']}." for r in insights.routes(case.facts))
    try:
        answer = ai.ask("Answer the person's question about their own case in under 180 words, in the language of the question. Rely on the LEGAL GUIDE; if it does not cover the question, say so and "
                        "suggest free legal aid on 15100. End with one clear next step. Do not predict who will win.",
                        f"LEGAL GUIDE\n{guide}\n\nROUTES\n{routes}\n\nCASE FACTS\n{ {k: case.facts.get(k) for k in ('summary', 'respondent', 'amount', 'state', 'incident_date', 'answers')} }\n\nQUESTION\n{body.question}", max_tokens=900)
        return {"answer": answer, "source": "ai", "rights": []}
    except ai.AIUnavailable:
        if answer := insights.quick_answer(body.question, case, step):
            return {"answer": answer, "source": "guide", "rights": []}
        words = {w for w in body.question.lower().split() if len(w) > 3}
        ranked = sorted(rights, key=lambda r: -sum(w.strip("?.,") in (r["title"] + r["text"]).lower() for w in words))[:2]
        return {"answer": f"We do not have a written answer to that exact question. These parts of our legal guide may help. For a personal answer, call free legal aid on 15100. Your next step: {step['title']}. {step['detail']}", "source": "guide", "rights": ranked}


