from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import (
    Domain, EventStatus, Hackathon, Organizer, ParticipationMode, RegistrationStatus,
)
from app.schemas import DomainOut, HackathonCard, HackathonDetail, Page, StatsOut, WinnerOut
from app.services.search import SORTS, Filters, search

router = APIRouter(prefix="/api", tags=["hackathons"])


def filters_dep(
    q: str | None = Query(None, max_length=200),
    country: str | None = Query(None, max_length=80),
    city: str | None = Query(None, max_length=120),
    mode: list[ParticipationMode] = Query(default_factory=list),
    event_status: list[EventStatus] = Query(default_factory=list),
    registration_status: list[RegistrationStatus] = Query(default_factory=list),
    domain: list[str] = Query(default_factory=list),
    organizer: str | None = Query(None, max_length=200),
    eligibility: str | None = Query(None, max_length=100),
    team_size: int | None = Query(None, ge=1, le=100),
    min_prize: float | None = Query(None, ge=0),
    max_prize: float | None = Query(None, ge=0),
    deadline_from: datetime | None = None,
    deadline_to: datetime | None = None,
    starts_from: datetime | None = None,
    starts_to: datetime | None = None,
    source: str | None = Query(None, max_length=50),
    verified_only: bool = False,
    include_demo: bool = True,
    sort: str = Query("recent", pattern="^(" + "|".join(SORTS) + ")$"),
) -> Filters:
    def aware(d):
        return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)
    return Filters(q=q, country=country, city=city, mode=mode, event_status=event_status,
                   registration_status=registration_status, domain=domain, organizer=organizer,
                   eligibility=eligibility, team_size=team_size, min_prize=min_prize, max_prize=max_prize,
                   deadline_from=aware(deadline_from), deadline_to=aware(deadline_to),
                   starts_from=aware(starts_from), starts_to=aware(starts_to), source=source,
                   verified_only=verified_only, include_demo=include_demo, sort=sort)


@router.get("/hackathons", response_model=Page[HackathonCard])
def list_hackathons(f: Filters = Depends(filters_dep), page: int = Query(1, ge=1),
                    page_size: int = Query(20, ge=1, le=100), db: Session = Depends(get_db)):
    return search(db, f, page, page_size)


@router.get("/hackathons/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    base = select(func.count()).select_from(Hackathon).where(Hackathon.is_archived.is_(False))

    def c(*conds):
        return db.scalar(base.where(*conds)) or 0
    total = c()
    real = c(Hackathon.is_demo.is_(False))
    return StatsOut(
        total=total,
        upcoming=c(Hackathon.event_status == EventStatus.UPCOMING),
        ongoing=c(Hackathon.event_status == EventStatus.ONGOING),
        completed=c(Hackathon.event_status == EventStatus.COMPLETED),
        registration_open=c(Hackathon.registration_status.in_([RegistrationStatus.OPEN,
                                                               RegistrationStatus.CLOSING_SOON])),
        closing_soon=c(Hackathon.registration_status == RegistrationStatus.CLOSING_SOON),
        countries=db.scalar(select(func.count(func.distinct(Hackathon.country)))
                            .where(Hackathon.is_archived.is_(False), Hackathon.country.is_not(None))) or 0,
        organizers=db.scalar(select(func.count(func.distinct(Hackathon.organizer_id)))
                             .where(Hackathon.is_archived.is_(False))) or 0,
        demo_only=total > 0 and real == 0,
    )


@router.get("/hackathons/calendar", response_model=list[HackathonCard])
def calendar(start: datetime, end: datetime, domain: list[str] = Query(default_factory=list),
             include_demo: bool = True, db: Session = Depends(get_db)):
    """Events whose dates or registration deadline fall inside [start, end]."""
    start = start if start.tzinfo else start.replace(tzinfo=timezone.utc)
    end = end if end.tzinfo else end.replace(tzinfo=timezone.utc)
    if end <= start or (end - start).days > 120:
        raise HTTPException(422, "Range must be positive and at most 120 days")
    f = Filters(domain=domain, include_demo=include_demo)
    from app.services.search import build_query
    conds = build_query(db, f)
    overlap = or_(
        Hackathon.registration_deadline.between(start, end),
        Hackathon.event_start.between(start, end),
        Hackathon.event_end.between(start, end),
        (Hackathon.event_start <= start) & (Hackathon.event_end >= end),
    )
    return db.scalars(select(Hackathon).where(*conds, overlap).order_by(Hackathon.event_start).limit(500)).unique().all()


@router.get("/hackathons/{slug}", response_model=HackathonDetail)
def detail(slug: str, db: Session = Depends(get_db)):
    h = db.scalar(select(Hackathon).where(Hackathon.slug == slug, Hackathon.is_archived.is_(False)))
    if not h:
        raise HTTPException(404, "Hackathon not found")
    out = HackathonDetail.model_validate(h)
    # Only winners verified from an official source are ever shown.
    out.verified_winners = [WinnerOut.model_validate(w) for w in h.winners if w.is_verified]
    return out


@router.get("/domains", response_model=list[DomainOut])
def domains(db: Session = Depends(get_db)):
    return db.scalars(select(Domain).order_by(Domain.name)).all()


@router.get("/domains/popular")
def popular_domains(db: Session = Depends(get_db)):
    from app.models import HackathonDomain
    rows = db.execute(
        select(Domain.name, Domain.slug, func.count(HackathonDomain.hackathon_id).label("n"))
        .join(HackathonDomain, HackathonDomain.domain_id == Domain.id, isouter=True)
        .join(Hackathon, (Hackathon.id == HackathonDomain.hackathon_id) & Hackathon.is_archived.is_(False),
              isouter=True)
        .group_by(Domain.id).order_by(func.count(HackathonDomain.hackathon_id).desc(), Domain.name)).all()
    return [{"name": n, "slug": s, "count": c} for n, s, c in rows]


@router.get("/organizers")
def organizers(q: str | None = Query(None, max_length=100), db: Session = Depends(get_db)):
    stmt = select(Organizer.id, Organizer.name).order_by(Organizer.name).limit(50)
    if q:
        stmt = stmt.where(Organizer.name.ilike(f"%{q}%"))
    return [{"id": i, "name": n} for i, n in db.execute(stmt)]
