"""Server-side search, filtering, sorting and pagination for hackathons."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.orm import Session

from app.models import (
    Domain, EventStatus, Hackathon, HackathonDomain, Organizer, ParticipationMode, RegistrationStatus,
)

SORTS = {
    "recent": [Hackathon.created_at.desc()],
    "deadline": [Hackathon.registration_deadline.is_(None), Hackathon.registration_deadline.asc()],
    "start": [Hackathon.event_start.is_(None), Hackathon.event_start.asc()],
    "prize": [Hackathon.prize_pool_usd.is_(None), Hackathon.prize_pool_usd.desc()],
    "past": [Hackathon.event_end.is_(None), Hackathon.event_end.desc()],
}


@dataclass
class Filters:
    q: str | None = None
    country: str | None = None
    city: str | None = None
    mode: list[ParticipationMode] = field(default_factory=list)
    event_status: list[EventStatus] = field(default_factory=list)
    registration_status: list[RegistrationStatus] = field(default_factory=list)
    domain: list[str] = field(default_factory=list)
    organizer: str | None = None
    eligibility: str | None = None
    team_size: int | None = None
    min_prize: float | None = None
    max_prize: float | None = None
    deadline_from: datetime | None = None
    deadline_to: datetime | None = None
    starts_from: datetime | None = None
    starts_to: datetime | None = None
    source: str | None = None
    verified_only: bool = False
    include_demo: bool = True
    sort: str = "recent"


def _fulltext_clause(db: Session, q: str):
    if db.bind.dialect.name == "mysql":
        # Uses the FULLTEXT index created in the migration; boolean mode with prefix terms.
        terms = " ".join(f"+{t}*" for t in re.findall(r"\w+", q)[:8] if len(t) >= 2)
        if terms:
            return text("MATCH(hackathons.title, hackathons.description) AGAINST (:ft IN BOOLEAN MODE)").bindparams(ft=terms)
    like = f"%{q.strip()}%"
    return or_(Hackathon.title.ilike(like), Hackathon.description.ilike(like),
               Hackathon.organizer.has(Organizer.name.ilike(like)))


def build_query(db: Session, f: Filters):
    conds = [Hackathon.is_archived.is_(False)]
    if f.q and f.q.strip():
        conds.append(_fulltext_clause(db, f.q))
    if f.country:
        conds.append(Hackathon.country.ilike(f.country.strip()))
    if f.city:
        like = f"%{f.city.strip()}%"
        conds.append(or_(Hackathon.city.ilike(like), Hackathon.location.ilike(like)))
    if f.mode:
        conds.append(Hackathon.participation_mode.in_(f.mode))
    if f.event_status:
        conds.append(Hackathon.event_status.in_(f.event_status))
    if f.registration_status:
        conds.append(Hackathon.registration_status.in_(f.registration_status))
    if f.domain:
        sub = (select(HackathonDomain.hackathon_id).join(Domain, Domain.id == HackathonDomain.domain_id)
               .where(Domain.slug.in_(f.domain)))
        conds.append(Hackathon.id.in_(sub))
    if f.organizer:
        conds.append(Hackathon.organizer.has(Organizer.name.ilike(f"%{f.organizer.strip()}%")))
    if f.eligibility:
        conds.append(Hackathon.eligibility.ilike(f"%{f.eligibility.strip()}%"))
    if f.team_size:
        conds.append(and_(or_(Hackathon.team_min_size.is_(None), Hackathon.team_min_size <= f.team_size),
                          or_(Hackathon.team_max_size.is_(None), Hackathon.team_max_size >= f.team_size)))
    if f.min_prize is not None:
        conds.append(Hackathon.prize_pool_usd >= f.min_prize)
    if f.max_prize is not None:
        conds.append(Hackathon.prize_pool_usd <= f.max_prize)
    if f.deadline_from:
        conds.append(Hackathon.registration_deadline >= f.deadline_from)
    if f.deadline_to:
        conds.append(Hackathon.registration_deadline <= f.deadline_to)
    if f.starts_from:
        conds.append(Hackathon.event_start >= f.starts_from)
    if f.starts_to:
        conds.append(Hackathon.event_start <= f.starts_to)
    if f.source:
        from app.models import Source
        conds.append(Hackathon.source.has(Source.key == f.source))
    if f.verified_only:
        conds.append(Hackathon.verification_status == "verified")
    if not f.include_demo:
        conds.append(Hackathon.is_demo.is_(False))
    return conds


def search(db: Session, f: Filters, page: int = 1, page_size: int = 20):
    page, page_size = max(page, 1), max(1, min(page_size, 100))
    conds = build_query(db, f)
    total = db.scalar(select(func.count()).select_from(Hackathon).where(*conds)) or 0
    order = SORTS.get(f.sort, SORTS["recent"]) + [Hackathon.id.desc()]
    items = db.scalars(select(Hackathon).where(*conds).order_by(*order)
                       .offset((page - 1) * page_size).limit(page_size)).unique().all()
    return {"items": items, "total": total, "page": page, "page_size": page_size,
            "pages": max(1, math.ceil(total / page_size))}
