"""Survivor vault. No name, email or account link; opened only with its code and PIN.

Contents are locked with a key wrapped by the PIN, so a copy of the database alone cannot be read,
and staff cannot open a vault. Deliberately neutral wording in URLs and errors.
"""
from __future__ import annotations

import base64
import io
import json
import secrets
import zipfile
from datetime import timedelta

from cryptography.fernet import Fernet
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.crypto import hash_token, seal, sha256, unseal, unwrap_key, wrap_key
from app.db import get_db
from app.deps import MEDIA_TYPES, file_response, limit, read_upload
from app.models import SafeGrant, SafeItem, SafeRequest, SafeVault, new_id, now
from app.services import health

router = APIRouter(prefix="/api/space", tags=["space"])
ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
MAX_FAILURES, LOCK_MINUTES, TOKEN_MINUTES = 5, 15, 30
MAX_ITEMS, MAX_BYTES = 120, 150 * 1024**2


def _code(prefix: str = "") -> str:
    return prefix + "-".join("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3))


def _norm(code: str) -> str:
    return "".join(c for c in code.upper() if c.isalnum())


class Space:
    def __init__(self, vault_id: str, key: bytes, grant_id: str | None):
        self.vault_id, self.grant_id, self.box = vault_id, grant_id, Fernet(base64.urlsafe_b64encode(key))

    def lock(self, data: bytes) -> bytes:
        return self.box.encrypt(data)

    def open(self, data: bytes) -> bytes:
        return self.box.decrypt(bytes(data))

    def owner(self) -> Space:
        if self.grant_id:
            raise HTTPException(403, "Only the owner can do this.")
        return self


def _token(vault_id: str, key: bytes, grant_id: str | None = None) -> str:
    return seal({"v": vault_id, "k": base64.b64encode(key).decode(), "g": grant_id}, "space", TOKEN_MINUTES * 60)


def space(x_vault_token: str = Header(max_length=1000), db: Session = Depends(get_db)) -> Space:
    data = unseal(x_vault_token, "space")
    if data is None or db.get(SafeVault, data["v"]) is None:
        raise HTTPException(401, "Please open it again.")
    if data["g"]:
        grant = db.get(SafeGrant, data["g"])
        if grant is None or grant.expires_at < now():
            raise HTTPException(401, "This access has ended.")
    return Space(data["v"], base64.b64decode(data["k"]), data["g"])


class NewSpace(BaseModel):
    pin: str = Field(min_length=6, max_length=64)


@router.post("/new", status_code=201, dependencies=[limit("space-new", 5, 3600)])
def create(body: NewSpace, db: Session = Depends(get_db)):
    if len(set(body.pin)) < 3 or body.pin in "01234567890" or body.pin in "09876543210":
        raise HTTPException(422, "Choose a PIN that is harder to guess.")
    code, key, salt = _code(), secrets.token_bytes(32), secrets.token_bytes(16)
    vault_id = hash_token(_norm(code))
    db.add(SafeVault(code_hash=vault_id, salt=salt, wrapped_key=wrap_key(key, body.pin, salt)))
    db.commit()
    return {"code": code, "token": _token(vault_id, key), "minutes": TOKEN_MINUTES}


class OpenSpace(BaseModel):
    code: str = Field(min_length=8, max_length=40)
    pin: str = Field(default="", max_length=64)


@router.post("/open", dependencies=[limit("space-open", 15, 900)])
def open_space(body: OpenSpace, db: Session = Depends(get_db)):
    code, wrong = _norm(body.code), HTTPException(401, "Those details do not match.")
    if code.startswith("S") and len(code) == 13:
        grant = db.query(SafeGrant).filter_by(code_hash=hash_token(code)).first()
        if grant is None or grant.expires_at < now() or (key := unwrap_key(grant.wrapped_key, code, grant.salt)) is None:
            raise wrong
        grant.last_used_at = now()
        db.commit()
        return {"token": _token(grant.vault_id, key, grant.id), "role": "helper", "minutes": TOKEN_MINUTES}
    vault = db.get(SafeVault, hash_token(code))
    if vault is None:
        raise wrong
    if vault.locked_until and vault.locked_until > now():
        raise HTTPException(423, "Too many wrong tries. Please wait 15 minutes.")
    # Count the attempt before checking it, so parallel guesses cannot slip past the lock.
    db.execute(update(SafeVault).where(SafeVault.code_hash == vault.code_hash).values(failed_attempts=SafeVault.failed_attempts + 1))
    db.commit()
    db.refresh(vault)
    key = unwrap_key(vault.wrapped_key, body.pin, vault.salt) if vault.failed_attempts <= MAX_FAILURES else None
    if key is None:
        if vault.failed_attempts >= MAX_FAILURES:
            vault.failed_attempts, vault.locked_until = 0, now() + timedelta(minutes=LOCK_MINUTES)
            db.commit()
        raise wrong
    vault.failed_attempts, vault.locked_until = 0, None
    db.commit()
    return {"token": _token(vault.code_hash, key), "role": "owner", "minutes": TOKEN_MINUTES}


def _items(db: Session, sp: Space) -> list[dict]:
    rows = db.execute(select(SafeItem.id, SafeItem.meta, SafeItem.created_at).where(SafeItem.vault_id == sp.vault_id).order_by(SafeItem.created_at.desc())).all()
    return [{"id": r.id, **json.loads(sp.open(r.meta)), "created_at": r.created_at.isoformat() + "Z"} for r in rows]


@router.get("")
def contents(sp: Space = Depends(space), db: Session = Depends(get_db)):
    requests = db.query(SafeRequest).filter_by(vault_id=sp.vault_id).order_by(SafeRequest.created_at.desc()).all()
    if sp.grant_id:
        requests = [r for r in requests if r.grant_id == sp.grant_id]
    grants = [] if sp.grant_id else db.query(SafeGrant).filter(SafeGrant.vault_id == sp.vault_id, SafeGrant.expires_at > now()).all()
    names = {g.id: sp.open(g.label).decode() for g in grants}
    return {"role": "helper" if sp.grant_id else "owner", "items": _items(db, sp),
            "grants": [{"id": g.id, "label": names[g.id], "expires_at": g.expires_at.isoformat() + "Z", "last_used_at": g.last_used_at.isoformat() + "Z" if g.last_used_at else None} for g in grants],
            "requests": [{"id": r.id, "text": sp.open(r.text).decode(), "done": r.done, "from": names.get(r.grant_id, ""), "created_at": r.created_at.isoformat() + "Z"} for r in requests],
            "signs": [{"id": k, "label": v[0]} for k, v in health.SIGNS.items()]}


def _add(db: Session, sp: Space, name: str, mime: str, data: bytes, note: str, kind: str) -> None:
    count, used = db.execute(select(func.count(), func.coalesce(func.sum(func.length(SafeItem.data)), 0)).where(SafeItem.vault_id == sp.vault_id)).one()
    if count >= MAX_ITEMS or used + len(data) > MAX_BYTES * 1.35:
        raise HTTPException(413, "This space is full. Download and delete some items first.")
    meta = {"name": name, "mime": mime, "size": len(data), "note": note, "kind": kind, "sha256": sha256(data)}
    db.add(SafeItem(id=new_id(), vault_id=sp.vault_id, meta=sp.lock(json.dumps(meta, ensure_ascii=False).encode()), data=sp.lock(data)))
    db.commit()


@router.post("/items", status_code=201, dependencies=[limit("space-add", 60, 3600)])
def add_file(file: UploadFile = File(...), note: str = Form("", max_length=1000), sp: Space = Depends(space), db: Session = Depends(get_db)):
    sp.owner()
    name, mime, data = read_upload(file, MEDIA_TYPES)
    _add(db, sp, name, mime, data, note.strip(), "file")
    return contents(sp, db)


class NewNote(BaseModel):
    title: str = Field(default="Note", max_length=120)
    text: str = Field(min_length=1, max_length=20000)


@router.post("/notes", status_code=201, dependencies=[limit("space-add", 60, 3600)])
def add_note(body: NewNote, sp: Space = Depends(space), db: Session = Depends(get_db)):
    sp.owner()
    _add(db, sp, (body.title.strip() or "Note") + ".txt", "text/plain", body.text.encode(), "", "note")
    return contents(sp, db)


@router.get("/items/{item_id}")
def get_item(item_id: str, sp: Space = Depends(space), db: Session = Depends(get_db)):
    row = db.query(SafeItem).filter_by(id=item_id, vault_id=sp.vault_id).first()
    if row is None:
        raise HTTPException(404, "Not found.")
    meta = json.loads(sp.open(row.meta))
    return file_response(sp.open(row.data), meta["name"], meta["mime"], inline=True)


@router.delete("/items/{item_id}")
def delete_item(item_id: str, sp: Space = Depends(space), db: Session = Depends(get_db)):
    sp.owner()
    db.query(SafeItem).filter_by(id=item_id, vault_id=sp.vault_id).delete()
    db.commit()
    return contents(sp, db)


class Signs(BaseModel):
    signs: list[str] = Field(min_length=1, max_length=20)


@router.post("/health")
def health_bridge(body: Signs):
    return health.assess(body.signs)


class NewGrant(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    days: int = Field(default=7, ge=1, le=60)


@router.post("/grants", status_code=201)
def create_grant(body: NewGrant, x_vault_token: str = Header(max_length=1000), sp: Space = Depends(space), db: Session = Depends(get_db)):
    sp.owner()
    key = base64.b64decode(unseal(x_vault_token, "space")["k"])
    code, salt = _code("S-"), secrets.token_bytes(16)
    db.add(SafeGrant(vault_id=sp.vault_id, code_hash=hash_token(_norm(code)), salt=salt, wrapped_key=wrap_key(key, _norm(code), salt), label=sp.lock(body.label.strip().encode()), expires_at=now() + timedelta(days=body.days)))
    db.commit()
    return {"code": code, **contents(sp, db)}


@router.delete("/grants/{grant_id}")
def end_grant(grant_id: str, sp: Space = Depends(space), db: Session = Depends(get_db)):
    sp.owner()
    db.query(SafeGrant).filter_by(id=grant_id, vault_id=sp.vault_id).delete()
    db.commit()
    return contents(sp, db)


class NewAsk(BaseModel):
    text: str = Field(min_length=3, max_length=500)


@router.post("/requests", status_code=201, dependencies=[limit("space-ask", 20, 3600)])
def ask_for(body: NewAsk, sp: Space = Depends(space), db: Session = Depends(get_db)):
    if not sp.grant_id:
        raise HTTPException(403, "Only a helper can ask for a document.")
    db.add(SafeRequest(vault_id=sp.vault_id, grant_id=sp.grant_id, text=sp.lock(body.text.strip().encode())))
    db.commit()
    return contents(sp, db)


@router.patch("/requests/{request_id}")
def finish_request(request_id: str, sp: Space = Depends(space), db: Session = Depends(get_db)):
    sp.owner()
    db.query(SafeRequest).filter_by(id=request_id, vault_id=sp.vault_id).update({"done": True})
    db.commit()
    return contents(sp, db)


@router.get("/export", dependencies=[limit("space-export", 10, 3600)])
def export(sp: Space = Depends(space), db: Session = Depends(get_db)):
    buffer, index = io.BytesIO(), ["Contents", "========", ""]
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, row in enumerate(db.query(SafeItem).filter_by(vault_id=sp.vault_id).order_by(SafeItem.created_at), 1):
            meta = json.loads(sp.open(row.meta))
            zf.writestr(f"{i:02d}-{meta['name']}", sp.open(row.data))
            index += [f"{i:02d}. {meta['name']}", f"    Added: {row.created_at:%Y-%m-%d %H:%M} UTC", f"    SHA-256: {meta['sha256']}", f"    Note: {meta['note'] or '-'}", ""]
        zf.writestr("00-index.txt", "\n".join(index))
    return file_response(buffer.getvalue(), "files.zip", "application/zip")


@router.delete("")
def erase(sp: Space = Depends(space), db: Session = Depends(get_db)):
    sp.owner()
    db.query(SafeVault).filter_by(code_hash=sp.vault_id).delete()
    db.commit()
    return {"ok": True}
