"""Saath: quietly find other people who have a problem with the same person or company.

Rules this file must keep:
- a phone, UPI ID or GST number is never stored or shown, only a keyed fingerprint and a masked hint;
- before both sides agree, a person sees only "Person 2", never a name, place, amount or story;
- there is no search and no public list.
"""
from __future__ import annotations

import re
import threading

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.crypto import match_code
from app.models import Case, ConfirmedEmail, Evidence, SaathConsent, SaathEntry, SaathGroup, SaathKey, SaathMessage, User, now
from app.services import store
from app.services.kb import CATEGORIES
from app.services.textparse import normalise

LABELS = {"phone": "phone number", "upi": "UPI ID", "gst": "GST number"}
GROUP_LIMIT = 100
_joining = threading.Lock()  # one worker: stops two people joining at the same moment from missing each other

_UPI = re.compile(r"[a-z0-9][a-z0-9._-]{1,63}@[a-z][a-z0-9]{1,30}")
_GST = re.compile(r"\d{2}[A-Z]{5}\d{4}[A-Z][0-9A-Z]Z[0-9A-Z]")
_36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


# --- Cleaning what people type -------------------------------------------------------------------

def _gst_ok(value: str) -> bool:
    total = 0
    for i, char in enumerate(value[:14]):
        n = _36.index(char) * (2 if i % 2 else 1)
        total += n // 36 + n % 36
    return _36[(36 - total % 36) % 36] == value[14]


def clean(kind: str, value: str) -> str | None:
    """The standard form of a detail, or None if it cannot be right."""
    value = normalise(value).strip()
    if kind == "phone":
        digits = re.sub(r"[\s().+-]", "", value)
        if not digits.isdigit():
            return None
        digits = digits.lstrip("0")
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        return digits if len(digits) in (10, 11) and len(set(digits)) > 2 and digits != "1234567890" else None
    if kind == "upi":
        value = value.lower().replace(" ", "")
        return value if _UPI.fullmatch(value) else None
    value = re.sub(r"[\s-]", "", value).upper()
    return value if _GST.fullmatch(value) and _gst_ok(value) else None


def hint(kind: str, value: str) -> str:
    if kind == "upi":
        name, bank = value.split("@")
        return f"{name[:2]}•••@{bank}"
    return f"{value[:2]}•••••{value[-3:]}"


def codes(kind: str, value: str) -> list[tuple[str, str, str]]:
    """(kind, fingerprint, hint). One detail can also prove another: 9876543210@upi contains a phone number."""
    # A GST number carries the business's PAN, which stays the same in every state.
    out = [(kind, match_code(f"{kind}:{value[2:12] if kind == 'gst' else value}"), hint(kind, value))]
    if kind == "upi" and (m := re.match(r"([6-9]\d{9})(-\d+)?@", value)):
        out.append(("phone", match_code(f"phone:{m[1]}"), ""))
    return out


def find_details(text: str) -> list[tuple[str, str]]:
    text = normalise(text)
    found = [("upi", m[0].lower()) for m in re.finditer(r"(?<![\w.@-])" + _UPI.pattern + r"(?![\w@-]|\.[a-z])", text, re.I)]
    found += [("gst", m[0].upper()) for m in re.finditer(r"(?<!\w)" + _GST.pattern + r"(?!\w)", text, re.I)]
    found += [("phone", m[0]) for m in re.finditer(r"(?<![\w@.-])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?![\w@]|-\d)", text)]
    return [(kind, value) for kind, raw in found if (value := clean(kind, raw))]


def suggestions(case: Case) -> list[dict]:
    """Numbers already in the story or proof, so nobody has to type them. The person picks which are theirs to use."""
    sender = (case.facts.get("sender") or {}).get("sender_contact", "")
    mine = {value for _, value in find_details(sender)}
    out: dict[tuple[str, str], dict] = {}
    for source, text in [("your story", case.story), *((e.filename, f"{e.note}\n{e.text}") for e in case.evidence)]:
        for kind, value in find_details(text):
            if value not in mine:
                out.setdefault((kind, value), {"kind": kind, "value": value, "from": source})
    return list(out.values())[:8]


# --- Joining and leaving -------------------------------------------------------------------------

def allowed(case: Case) -> bool:
    return not CATEGORIES[case.category].sensitive


def entry_for(db: Session, case_id: str) -> SaathEntry | None:
    return db.query(SaathEntry).filter_by(case_id=case_id).first()


def _same_details(db: Session, wanted: list[str], user_id: str) -> list[SaathEntry]:
    """Other people's entries that share a fingerprint, oldest first."""
    return (db.query(SaathEntry).join(Case, Case.id == SaathEntry.case_id).filter(
        SaathEntry.id.in_(select(SaathKey.entry_id).where(SaathKey.code.in_(wanted))), Case.user_id != user_id).order_by(SaathEntry.created_at).all())


def _members(db: Session, group_id: str) -> list[SaathEntry]:
    return db.query(SaathEntry).filter_by(group_id=group_id).order_by(SaathEntry.number).all()


def own_other_case(db: Session, case: Case, wanted: list[str]) -> bool:
    return db.query(SaathKey).join(SaathEntry, SaathEntry.id == SaathKey.entry_id).join(Case, Case.id == SaathEntry.case_id).filter(
        SaathKey.code.in_(wanted), Case.user_id == case.user_id, Case.id != case.id).first() is not None


def join(db: Session, case: Case, details: list[tuple[str, str]]) -> tuple[SaathEntry, list[Case]]:
    """Take part with this case. Returns the entry and the cases of people who should hear about it. Commits."""
    keys = {code: (kind, tip) for kind, value in details for kind, code, tip in codes(kind, value)}
    with _joining:
        matches = _same_details(db, list(keys), case.user_id)
        sizes = dict(db.query(SaathEntry.group_id, func.count()).filter(SaathEntry.group_id.in_({m.group_id for m in matches})).group_by(SaathEntry.group_id).all())
        homes = [g for g in dict.fromkeys(m.group_id for m in matches) if sizes[g] < GROUP_LIMIT]
        group = db.get(SaathGroup, max(homes, key=sizes.get)) if homes else SaathGroup()
        db.add(group)
        db.flush()
        # Someone still waiting alone can be brought in. Groups that already exist are never merged:
        # that would show their messages to people they did not choose.
        for m in matches:
            if m.group_id != group.id and sizes[m.group_id] == 1 and not db.query(SaathMessage).filter_by(group_id=m.group_id).first():
                old, m.group_id = m.group_id, group.id
                group.last_number += 1
                m.number = group.last_number
                db.flush()
                db.query(SaathGroup).filter_by(id=old).delete()
        group.last_number += 1
        entry = SaathEntry(case_id=case.id, group_id=group.id, number=group.last_number)
        db.add(entry)
        db.flush()
        for code, (kind, tip) in keys.items():
            db.add(SaathKey(entry_id=entry.id, kind=kind, code=code, hint=tip))
        others = [db.get(Case, m.case_id) for m in _members(db, group.id) if m.id != entry.id]
        store.log_event(db, case, "system", "Joined Saath")
        for other in others:
            store.log_event(db, other, "system", "Saath: one more person matched")
        db.commit()
    return entry, others


def leave(db: Session, case_id: str) -> None:
    """Removes the entry with its fingerprints, consents and messages. The caller commits."""
    if entry := entry_for(db, case_id):
        group_id = entry.group_id
        db.delete(entry)
        db.flush()
        if not db.query(SaathEntry).filter_by(group_id=group_id).first():
            db.query(SaathGroup).filter_by(id=group_id).delete()


# --- What a person may see -----------------------------------------------------------------------

def _consents(db: Session, entry: SaathEntry) -> tuple[set[str], set[str]]:
    rows = db.query(SaathConsent).filter(or_(SaathConsent.from_id == entry.id, SaathConsent.to_id == entry.id)).all()
    return {r.to_id for r in rows if r.from_id == entry.id}, {r.from_id for r in rows if r.to_id == entry.id}


def partners(db: Session, entry: SaathEntry) -> list[SaathEntry]:
    """People where both sides have agreed."""
    given, received = _consents(db, entry)
    return [m for m in _members(db, entry.group_id) if m.id in given & received and m.card]


def shared_files(db: Session, entry: SaathEntry) -> list[Evidence]:
    ids = (entry.card or {}).get("files") or []
    return db.query(Evidence).filter(Evidence.case_id == entry.case_id, Evidence.id.in_(ids)).order_by(Evidence.created_at).all() if ids else []


def badge(db: Session, case: Case) -> dict | None:
    """Small summary for the case list."""
    entry = entry_for(db, case.id)
    if entry is None:
        return None
    others = db.query(SaathEntry).filter(SaathEntry.group_id == entry.group_id, SaathEntry.id != entry.id).count()
    given, received = _consents(db, entry)
    unread = db.query(SaathMessage).filter(SaathMessage.group_id == entry.group_id, SaathMessage.entry_id != entry.id, SaathMessage.created_at > entry.read_at).count()
    return {"others": others, "asking": len(received - given), "unread": unread}


def view(db: Session, entry: SaathEntry) -> dict:
    members = _members(db, entry.group_id)
    ids = [m.id for m in members]
    keys: dict[str, list[SaathKey]] = {i: [] for i in ids}
    for key in db.query(SaathKey).filter(SaathKey.entry_id.in_(ids)):
        keys[key.entry_id].append(key)
    mine = {k.code for k in keys[entry.id]}
    given, received = _consents(db, entry)
    case_ids = [m.case_id for m in members]
    with_proof = set(db.scalars(select(Evidence.case_id).where(Evidence.case_id.in_(case_ids)).distinct()))
    checked = set(db.scalars(select(Case.id).join(ConfirmedEmail, ConfirmedEmail.user_id == Case.user_id).where(Case.id.in_(case_ids))))
    people = []
    for m in members:
        if m.id == entry.id:
            continue
        both = m.id in given and m.id in received and m.card
        people.append({
            "id": m.id, "alias": f"Person {m.number}", "joined": m.created_at.date().isoformat(), "matched": sorted({LABELS[k.kind] for k in keys[m.id] if k.code in mine}),
            "has_proof": m.case_id in with_proof, "email_checked": m.case_id in checked, "i_agreed": m.id in given, "they_agreed": m.id in received,
            "card": {**{k: v for k, v in m.card.items() if k != "files"}, "files": [{"id": e.id, "filename": e.filename, "mime": e.mime, "size": e.size} for e in shared_files(db, m)]} if both else None})
    names = {m.id: f"Person {m.number}" for m in members} | {p["id"]: p["card"]["name"] for p in people if p["card"]}
    rows = db.query(SaathMessage).filter_by(group_id=entry.group_id).order_by(SaathMessage.created_at.desc()).limit(200).all()[::-1]
    if any(r.created_at > entry.read_at for r in rows):
        entry.read_at = now()
        db.commit()
    open_cards = [p["card"] for p in people if p["card"]]
    elsewhere = [e for e in _same_details(db, list(mine), db.get(Case, entry.case_id).user_id) if e.group_id != entry.group_id]
    return {"joined": True, "alias": f"Person {entry.number}", "card": entry.card, "keys": [{"kind": LABELS[k.kind], "hint": k.hint} for k in keys[entry.id] if k.hint], "people": people, "elsewhere": len(elsewhere),
            "together": {"people": len(open_cards) + 1, "amount": sum(c.get("amount") or 0 for c in [entry.card, *open_cards])} if open_cards else None,
            "messages": [{"id": r.id, "mine": r.entry_id == entry.id, "from": names[r.entry_id], "text": r.text, "at": r.created_at.isoformat() + "Z"} for r in rows]}


def people_to_email(db: Session, cases: list[Case]) -> list[tuple[str, str]]:
    """(email, case id) for owners who allow emails."""
    owners = {u.id: u for u in db.query(User).filter(User.id.in_({c.user_id for c in cases}))}
    return [(u.email, c.id) for c in cases if (u := owners.get(c.user_id)) and u.email and u.email_reminders]
