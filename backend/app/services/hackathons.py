"""Create / update canonical hackathons with change history and status classification."""
from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    AdminVerification, Domain, EventChangeHistory, Hackathon, Organizer, QueueStatus, Source,
    VerificationKind, VerificationStatus,
)
from app.schemas import HackathonIn, HackathonUpdate
from app.services import notifications, status_engine
from app.services.normalize import (
    ensure_aware, normalize_name, normalize_title, normalize_url, slugify, to_usd,
)

DATE_FIELDS = ("registration_start", "registration_deadline", "event_start", "event_end")
TRACKED_FIELDS = (
    "title", "description", "official_url", "registration_url", "banner_url", *DATE_FIELDS, "timezone",
    "prize_pool", "prize_currency", "prize_details", "location", "city", "country", "participation_mode",
    "team_min_size", "team_max_size", "eligibility", "problem_statements", "schedule", "verification_status",
)


def get_or_create_organizer(db: Session, name: str | None, website: str | None = None) -> Organizer | None:
    if not name or not name.strip():
        return None
    norm = normalize_name(name)
    org = db.scalar(select(Organizer).where(Organizer.normalized_name == norm))
    if org is None:
        org = Organizer(name=name.strip()[:200], normalized_name=norm, website=str(website) if website else None)
        db.add(org)
        db.flush()
    elif website and not org.website:
        org.website = str(website)
    return org


def resolve_domains(db: Session, slugs: list[str]) -> list[Domain]:
    if not slugs:
        return []
    return list(db.scalars(select(Domain).where(Domain.slug.in_([s.lower() for s in slugs]))))


def unique_slug(db: Session, title: str, start: datetime | None, exclude_id: int | None = None) -> str:
    base = slugify(title)
    if start:
        base = f"{base}-{start.year}" if str(start.year) not in base else base
    slug, n = base, 2
    while True:
        existing = db.scalar(select(Hackathon.id).where(Hackathon.slug == slug))
        if existing is None or existing == exclude_id:
            return slug
        slug, n = f"{base}-{n}", n + 1


def _str(v):
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v.normalize())
    if hasattr(v, "value"):
        return v.value
    if isinstance(v, (list, dict)):
        return json.dumps(v, default=str, sort_keys=True)
    return str(v)


def _prepare(values: dict, tz_name: str) -> dict:
    out = {}
    for k, v in values.items():
        if k in DATE_FIELDS:
            v = ensure_aware(v, tz_name)
        elif k in ("official_url", "registration_url", "banner_url") and v is not None:
            v = str(v)
        out[k] = v
    return out


def create_hackathon(db: Session, data: HackathonIn, source: Source, *, changed_by: str,
                     verification_status: VerificationStatus = VerificationStatus.UNVERIFIED,
                     is_demo: bool = False, now: datetime | None = None) -> Hackathon:
    fields = data.model_dump(exclude={"organizer_name", "organizer_website", "domains"})
    fields = _prepare(fields, data.timezone)
    h = Hackathon(**fields)
    h.normalized_title = normalize_title(data.title)
    h.official_url_normalized = normalize_url(h.official_url)
    h.registration_url_normalized = normalize_url(h.registration_url)
    h.prize_pool_usd = to_usd(h.prize_pool, h.prize_currency)
    h.slug = unique_slug(db, data.title, h.event_start)
    h.source = source
    h.organizer = get_or_create_organizer(db, data.organizer_name, data.organizer_website)
    h.domains = resolve_domains(db, data.domains)
    h.verification_status = verification_status
    h.is_demo = is_demo
    status_engine.apply_to(h, now=now, closing_soon_days=settings.CLOSING_SOON_DAYS)
    db.add(h)
    db.flush()
    db.add(EventChangeHistory(hackathon_id=h.id, field_name="__created__", new_value=h.title, changed_by=changed_by))
    if h.needs_verification:
        flag_missing_dates(db, h)
    notifications.notify_new_hackathon(db, h)
    return h


def flag_missing_dates(db: Session, h: Hackathon) -> None:
    exists = db.scalar(select(AdminVerification.id).where(
        AdminVerification.hackathon_id == h.id, AdminVerification.kind == VerificationKind.MISSING_DATES,
        AdminVerification.status == QueueStatus.OPEN))
    if exists:
        return
    c = status_engine.classify(registration_start=h.registration_start, registration_deadline=h.registration_deadline,
                               event_start=h.event_start, event_end=h.event_end)
    db.add(AdminVerification(kind=VerificationKind.MISSING_DATES, hackathon_id=h.id,
                             reason="Dates missing or ambiguous: " + (", ".join(c.reasons) or "unknown")))


def update_hackathon(db: Session, h: Hackathon, data: HackathonUpdate | dict, *, changed_by: str,
                     now: datetime | None = None) -> list[str]:
    """Apply a partial update. Returns the list of changed field names."""
    values = data.model_dump(exclude_unset=True) if isinstance(data, HackathonUpdate) else dict(data)
    org_name = values.pop("organizer_name", None)
    domain_slugs = values.pop("domains", None)
    tz_name = values.get("timezone") or h.timezone
    values = _prepare(values, tz_name)

    changed: list[str] = []
    old_dates = {f: getattr(h, f) for f in DATE_FIELDS}
    for k, new in values.items():
        if k not in TRACKED_FIELDS:
            continue
        old = getattr(h, k)
        if _str(old) == _str(new):
            continue
        setattr(h, k, new)
        changed.append(k)
        db.add(EventChangeHistory(hackathon_id=h.id, field_name=k, old_value=_str(old), new_value=_str(new),
                                  changed_by=changed_by))
    if org_name is not None:
        org = get_or_create_organizer(db, org_name)
        if (org.id if org else None) != h.organizer_id:
            db.add(EventChangeHistory(hackathon_id=h.id, field_name="organizer",
                                      old_value=h.organizer.name if h.organizer else None,
                                      new_value=org.name if org else None, changed_by=changed_by))
            h.organizer = org
            changed.append("organizer")
    if domain_slugs is not None:
        new_domains = resolve_domains(db, domain_slugs)
        if {d.id for d in new_domains} != {d.id for d in h.domains}:
            h.domains = new_domains
            changed.append("domains")

    if "title" in changed:
        h.normalized_title = normalize_title(h.title)
        h.slug = unique_slug(db, h.title, h.event_start, exclude_id=h.id)
    if "official_url" in changed:
        h.official_url_normalized = normalize_url(h.official_url)
    if "registration_url" in changed:
        h.registration_url_normalized = normalize_url(h.registration_url)
    if {"prize_pool", "prize_currency"} & set(changed):
        h.prize_pool_usd = to_usd(h.prize_pool, h.prize_currency)

    prev_reg = h.registration_status
    status_engine.apply_to(h, now=now, closing_soon_days=settings.CLOSING_SOON_DAYS)
    if h.needs_verification:
        db.flush()
        flag_missing_dates(db, h)

    date_changes = [f for f in DATE_FIELDS if f in changed]
    if date_changes:
        notifications.notify_date_change(db, h, {f: (old_dates[f], getattr(h, f)) for f in date_changes})
    elif changed:
        notifications.notify_saved_update(db, h, changed)
    if prev_reg.value == "not_open" and h.registration_status.value in ("open", "closing_soon"):
        notifications.notify_registration_open(db, h)
    return changed
