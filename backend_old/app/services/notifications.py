"""Notifications: in-app first, with a pluggable channel layer for email later."""
from __future__ import annotations

import logging
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    Application, Bookmark, Hackathon, Notification, RegistrationStatus, User, UserPreference,
)

log = logging.getLogger("hackradar.notifications")


# ------------------------------------------------------------------ channels
class EmailChannel:
    """Sends queued notifications by SMTP. Inactive unless SMTP_* env vars are set."""

    @staticmethod
    def enabled() -> bool:
        return bool(settings.SMTP_HOST and settings.SMTP_FROM)

    def send(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = settings.SMTP_FROM, to, subject
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
            s.starttls()
            if settings.SMTP_USER:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD or "")
            s.send_message(msg)


def deliver_pending_emails(db: Session, limit: int = 200) -> int:
    if not EmailChannel.enabled():
        return 0
    ch, sent = EmailChannel(), 0
    rows = db.execute(
        select(Notification, User).join(User, User.id == Notification.user_id)
        .join(UserPreference, UserPreference.user_id == User.id)
        .where(Notification.emailed_at.is_(None), UserPreference.email_notifications.is_(True))
        .limit(limit)).all()
    for n, u in rows:
        try:
            ch.send(u.email, n.title, n.body or n.title)
            n.emailed_at = datetime.now(timezone.utc)
            sent += 1
        except Exception as exc:  # noqa: BLE001 - keep the batch going
            log.warning("email to user %s failed: %s", u.id, exc)
    db.commit()
    return sent


# ------------------------------------------------------------------- helpers
def _push(db: Session, user_id: int, kind: str, title: str, body: str | None, hackathon_id: int | None,
          dedupe_key: str) -> bool:
    exists = db.scalar(select(Notification.id).where(Notification.user_id == user_id,
                                                     Notification.dedupe_key == dedupe_key))
    if exists:
        return False
    db.add(Notification(user_id=user_id, kind=kind, title=title[:255], body=body, hackathon_id=hackathon_id,
                        dedupe_key=dedupe_key[:120]))
    return True


def _followers(db: Session, hackathon_id: int, pref_attr: str | None = None) -> list[int]:
    ids = set(db.scalars(select(Bookmark.user_id).where(Bookmark.hackathon_id == hackathon_id)))
    ids |= set(db.scalars(select(Application.user_id).where(Application.hackathon_id == hackathon_id)))
    if not ids or not pref_attr:
        return sorted(ids)
    opted_out = set(db.scalars(select(UserPreference.user_id).where(
        UserPreference.user_id.in_(ids), getattr(UserPreference, pref_attr).is_(False))))
    return sorted(ids - opted_out)


def _fmt(dt: datetime | None) -> str:
    return dt.strftime("%d %b %Y %H:%M UTC") if dt else "not announced"


# --------------------------------------------------------------- triggers
def notify_new_hackathon(db: Session, h: Hackathon) -> int:
    if h.is_demo or not h.domains:
        return 0
    slugs = {d.slug for d in h.domains}
    count = 0
    for pref in db.scalars(select(UserPreference).where(UserPreference.notify_new_in_domains.is_(True))):
        if slugs & set(pref.preferred_domains or []):
            count += _push(db, pref.user_id, "new_in_domain", f"New hackathon: {h.title}",
                           f"A new {', '.join(d.name for d in h.domains)} hackathon was listed.", h.id,
                           f"new:{h.id}")
    return count


def notify_date_change(db: Session, h: Hackathon, changes: dict) -> int:
    stamp = int(datetime.now(timezone.utc).timestamp())
    body = "; ".join(f"{k.replace('_', ' ')}: {_fmt(a)} → {_fmt(b)}" for k, (a, b) in changes.items())
    return sum(_push(db, uid, "date_change", f"Dates changed: {h.title}", body, h.id, f"date:{h.id}:{stamp}")
               for uid in _followers(db, h.id, "notify_saved_updates"))


def notify_saved_update(db: Session, h: Hackathon, fields: list[str]) -> int:
    stamp = int(datetime.now(timezone.utc).timestamp())
    body = "Updated: " + ", ".join(f.replace("_", " ") for f in fields)
    return sum(_push(db, uid, "update", f"Event updated: {h.title}", body, h.id, f"upd:{h.id}:{stamp}")
               for uid in _followers(db, h.id, "notify_saved_updates"))


def notify_registration_open(db: Session, h: Hackathon) -> int:
    return sum(_push(db, uid, "registration_open", f"Registration is open: {h.title}",
                     f"Deadline: {_fmt(h.registration_deadline)}", h.id, f"regopen:{h.id}")
               for uid in _followers(db, h.id, "notify_saved_updates"))


def notify_deadlines(db: Session, now: datetime | None = None, days: int | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    days = days or settings.CLOSING_SOON_DAYS
    soon = db.scalars(select(Hackathon).where(
        Hackathon.is_archived.is_(False),
        Hackathon.registration_deadline.between(now, now + timedelta(days=days)))).unique().all()
    count = 0
    for h in soon:
        for uid in _followers(db, h.id, "notify_deadlines"):
            count += _push(db, uid, "deadline", f"Registration closes soon: {h.title}",
                           f"Deadline: {_fmt(h.registration_deadline)}", h.id,
                           f"deadline:{h.id}:{h.registration_deadline.date().isoformat()}")
    db.commit()
    return count


def refresh_all_statuses(db: Session, now: datetime | None = None) -> int:
    """Scheduled job: re-classify every active event; fire registration-open notifications."""
    from app.services import status_engine  # local import to avoid a cycle
    now = now or datetime.now(timezone.utc)
    changed = 0
    q = select(Hackathon).where(Hackathon.is_archived.is_(False), or_(
        Hackathon.event_status != "completed", Hackathon.registration_status != "closed"))
    for h in db.scalars(q).unique():
        before = h.registration_status
        if status_engine.apply_to(h, now=now, closing_soon_days=settings.CLOSING_SOON_DAYS):
            changed += 1
            if before == RegistrationStatus.NOT_OPEN and h.registration_status in (
                    RegistrationStatus.OPEN, RegistrationStatus.CLOSING_SOON):
                notify_registration_open(db, h)
    db.commit()
    return changed
