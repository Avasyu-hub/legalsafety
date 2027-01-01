"""Request helpers: current user, access checks, rate limits and safe uploads."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import timedelta
from pathlib import PurePath

from fastapi import Depends, HTTPException, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.config import get_settings
from app.crypto import hash_token, new_token
from app.db import get_db
from app.models import Case, CaseShare, HelpRequest, LoginSession, User, now

COOKIE = "jp_session"
SESSION_DAYS = 90


# --- Sessions ------------------------------------------------------------------------------------

def start_session(db: Session, response: Response, user: User) -> None:
    token = new_token()
    db.add(LoginSession(token_hash=hash_token(token), user_id=user.id,
                        expires_at=now() + timedelta(days=SESSION_DAYS)))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True,
                        samesite="lax", secure=get_settings().is_production, path="/")


def end_session(db: Session, request: Request, response: Response) -> None:
    if token := request.cookies.get(COOKIE):
        db.query(LoginSession).filter_by(token_hash=hash_token(token)).delete()
        db.commit()
    response.delete_cookie(COOKIE, path="/")


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    session = db.get(LoginSession, hash_token(token))
    if session is None or session.expires_at < now():
        return None
    user = db.get(User, session.user_id)
    if user and user.last_seen < now() - timedelta(hours=1):
        user.last_seen = now()
        db.commit()
    return user


def current_user(response: Response, db: Session = Depends(get_db),
                 user: User | None = Depends(optional_user)) -> User:
    """The signed-in user, or a new private guest so people can start without an account."""
    if user is None:
        user = User()
        db.add(user)
        db.flush()
        start_session(db, response, user)
    return user


def signed_in_user(user: User | None = Depends(optional_user)) -> User:
    if user is None or user.is_guest:
        raise HTTPException(401, "Please sign in to continue.")
    return user


def admin_user(user: User = Depends(signed_in_user)) -> User:
    if user.role != "admin":
        raise HTTPException(404, "Not found")
    return user


# --- Case access ---------------------------------------------------------------------------------

class CaseAccess:
    def __init__(self, case: Case, role: str, actor: str):
        self.case, self.role, self.actor = case, role, actor  # role: owner | help | view

    def require(self, *roles: str) -> Case:
        if self.role not in roles:
            raise HTTPException(403, "You have view-only access to this case.")
        return self.case


def case_access(case_id: str, request: Request, db: Session = Depends(get_db),
                user: User | None = Depends(optional_user)) -> CaseAccess:
    case = db.get(Case, case_id)
    if case is not None:
        if user and case.user_id == user.id:
            return CaseAccess(case, "owner", "you")
        if token := request.headers.get("x-share-token") or request.query_params.get("share"):
            share = db.query(CaseShare).filter_by(token_hash=hash_token(token), case_id=case.id).first()
            if share and share.expires_at > now():
                share.last_used_at = now()
                db.commit()
                return CaseAccess(case, share.role, share.label)
        if user and user.role == "advocate":
            linked = db.query(HelpRequest).filter_by(
                case_id=case.id, advocate_id=user.id, status="accepted").first()
            if linked:
                return CaseAccess(case, "view", user.name)
    # Same answer for "missing" and "not yours", so case IDs cannot be probed.
    raise HTTPException(404, "We could not find that case, or you do not have access to it.")


# --- Rate limiting (per process; enough for a single web service) ---------------------------------

_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()


def client_ip(request: Request) -> str:
    if (name := get_settings().client_ip_header) and (value := request.headers.get(name)):
        return value.split(",")[-1].strip()  # the last entry is the one our own proxy added
    return request.client.host if request.client else "unknown"


def hit(key: str, limit: int, seconds: int) -> None:
    moment = time.monotonic()
    with _hits_lock:
        window = _hits[key]
        while window and window[0] < moment - seconds:
            window.popleft()
        if len(window) >= limit:
            wait = int(seconds - (moment - window[0])) + 1
            raise HTTPException(429, f"Too many requests. Please try again in about {max(1, wait // 60)} min.",
                                headers={"Retry-After": str(wait)})
        window.append(moment)
        if len(_hits) > 20_000:
            for stale in [k for k, v in _hits.items() if not v or v[-1] < moment - 3600]:
                del _hits[stale]


def limit(name: str, count: int, seconds: int):
    def dependency(request: Request) -> None:
        hit(f"{name}:{client_ip(request)}", count, seconds)
    return Depends(dependency)


# --- Uploads --------------------------------------------------------------------------------------

DOCUMENT_TYPES = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt"}
MEDIA_TYPES = DOCUMENT_TYPES | {".mp4", ".mov", ".webm", ".mp3", ".m4a", ".wav", ".ogg", ".opus", ".docx"}
_MIME = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".webp": "image/webp", ".txt": "text/plain", ".mp4": "video/mp4", ".mov": "video/quicktime",
         ".webm": "video/webm", ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav",
         ".ogg": "audio/ogg", ".opus": "audio/ogg",
         ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def read_upload(file: UploadFile, allowed: set[str]) -> tuple[str, str, bytes]:
    """Return (safe filename, trusted mime type, bytes). The browser's content type is ignored."""
    name = PurePath((file.filename or "file").replace("\\", "/")).name
    name = "".join(c for c in name if c.isprintable() and c not in '"<>|:*?')[:120] or "file"
    ext = PurePath(name).suffix.lower()
    if ext not in allowed:
        raise HTTPException(415, "That file type is not supported here. Use: "
                            + ", ".join(sorted(e[1:].upper() for e in allowed)))
    cap = get_settings().max_upload_bytes
    data = file.file.read(cap + 1)
    if not data:
        raise HTTPException(422, "That file is empty.")
    if len(data) > cap:
        raise HTTPException(413, f"That file is larger than {get_settings().max_upload_mb} MB.")
    return name, _MIME[ext], data


def file_response(data: bytes, filename: str, mime: str, inline: bool = False) -> Response:
    from urllib.parse import quote
    disposition = "inline" if inline and mime.startswith(("image/", "audio/", "video/", "application/pdf")) else "attachment"
    ascii_name = filename.encode("ascii", "ignore").decode().replace('"', "").strip() or "download"
    return Response(data, media_type=mime, headers={
        "Content-Disposition": f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}",
        "Cache-Control": "private, no-store"})
