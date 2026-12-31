"""Daily deadline emails, plus clean-up of expired sessions, links and abandoned guests."""
from __future__ import annotations

import logging
import threading
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import or_, select, update

from app.config import get_settings
from app.db import SessionLocal
from app.models import AdvocateProfile, Case, CaseShare, CourtSession, Deadline, EmergencyContact, LoginSession, MemoryItem, SafeGrant, User, now
from app.services import mailer
from app.services.textparse import nice

log = logging.getLogger("jurispath.reminders")
REMIND_AT = (7, 3, 1, 0)


def is_due(d: Deadline, today: date) -> bool:
    left = (d.due_on - today).days
    return not d.done and left >= 0 and d.reminded_on != today and (left == d.lead_days or left in REMIND_AT)


def send_due(today: date | None = None) -> int:
    today = today or date.today()
    if not get_settings().email_enabled:
        return 0
    sent = 0
    with SessionLocal() as db:
        rows = db.execute(select(Deadline, User).join(User, User.id == Deadline.user_id).where(
            Deadline.done.is_(False), Deadline.due_on >= today, Deadline.due_on <= today + timedelta(days=120),
            User.email.is_not(None), User.email_reminders.is_(True))).all()
        by_user: dict[str, list[Deadline]] = defaultdict(list)
        users: dict[str, User] = {}
        for d, user in rows:
            if is_due(d, today):
                by_user[user.id].append(d)
                users[user.id] = user
        for user_id, items in by_user.items():
            ids = [d.id for d in items]
            # Claim first, so two running copies of the app never send the same reminder.
            claimed = db.execute(update(Deadline).where(Deadline.id.in_(ids), or_(Deadline.reminded_on.is_(None), Deadline.reminded_on != today)).values(reminded_on=today)).rowcount
            db.commit()
            if not claimed:
                continue
            lines = "\n".join(f"- {nice(d.due_on)}: {d.title}\n  {d.basis}" for d in sorted(items, key=lambda d: d.due_on))
            user = users[user_id]
            ok = mailer.send(user.email, f"{len(items)} date{'s' * (len(items) != 1)} to watch",
                             f"Hello {user.name or 'there'},\n\nThese dates are coming up:\n\n{lines}\n\nOpen your cases: {get_settings().app_url.rstrip('/')}/cases\n\nTo stop these emails, open Account and turn off reminders.\n\nJurisPath")
            if ok:
                sent += 1
            else:
                db.execute(update(Deadline).where(Deadline.id.in_(ids)).values(reminded_on=None))
                db.commit()
    return sent


def clean_up() -> None:
    moment = now()
    with SessionLocal() as db:
        db.query(LoginSession).filter(LoginSession.expires_at < moment).delete()
        db.query(CaseShare).filter(CaseShare.expires_at < moment - timedelta(days=30)).delete()
        db.query(SafeGrant).filter(SafeGrant.expires_at < moment - timedelta(days=30)).delete()
        # Guests who never saved anything. Guests with any data are kept.
        empty = select(User.id).where(User.email.is_(None), User.last_seen < moment - timedelta(days=30))
        for table in (Case, MemoryItem, Deadline, CourtSession, EmergencyContact):
            empty = empty.where(~select(table.id).where(table.user_id == User.id).exists())
        empty = empty.where(~select(AdvocateProfile.user_id).where(AdvocateProfile.user_id == User.id).exists())
        db.query(User).filter(User.id.in_(empty)).delete(synchronize_session=False)
        db.commit()


def run_forever(stop: threading.Event) -> None:
    """Runs in a daemon thread: once shortly after start, then hourly."""
    pause = 20
    while not stop.wait(pause):
        pause = 3600
        try:
            send_due()
            clean_up()
        except Exception:
            log.exception("Reminder run failed")
