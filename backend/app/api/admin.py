"""Admin-only API. Every route requires the admin role (checked against the DB)."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.db.session import get_db
from app.integrations import MANUAL_SOURCE_KEY, REGISTRY
from app.integrations.organizer_submission import approve
from app.models import (
    AdminVerification, Application, Bookmark, EventChangeHistory, EventProject, EventSource, EventWinner,
    Hackathon, IngestionLog, QueueStatus, Role, Source, SubmissionStatus, User, OrganizerSubmission,
    VerificationKind, VerificationStatus,
)
from app.schemas import (
    ChangeOut, HackathonDetail, HackathonIn, HackathonUpdate, IngestionLogOut, Page, ResolveIn, ReviewIn,
    SourceOut, SourceUpdate, SubmissionOut, UserAdminUpdate, UserOut, VerificationItemOut, WinnerIn, WinnerOut,
)
from app.services import notifications
from app.services.hackathons import create_hackathon, update_hackathon

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _h(db: Session, hid: int) -> Hackathon:
    h = db.get(Hackathon, hid)
    if not h:
        raise HTTPException(404, "Hackathon not found")
    return h


def _source(db: Session, key: str) -> Source:
    s = db.scalar(select(Source).where(Source.key == key))
    if not s:
        raise HTTPException(500, f"Source {key} missing; run bootstrap")
    return s


# ------------------------------------------------------------ analytics
@router.get("/analytics")
def analytics(db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    count = lambda m, *c: db.scalar(select(func.count()).select_from(m).where(*c)) or 0  # noqa: E731
    by_status = dict(db.execute(select(Hackathon.event_status, func.count()).where(Hackathon.is_archived.is_(False))
                                .group_by(Hackathon.event_status)).all())
    by_source = db.execute(select(Source.name, func.count(Hackathon.id)).join(Hackathon, Hackathon.source_id == Source.id)
                           .where(Hackathon.is_archived.is_(False)).group_by(Source.name)).all()
    by_mode = dict(db.execute(select(Hackathon.participation_mode, func.count())
                              .where(Hackathon.is_archived.is_(False)).group_by(Hackathon.participation_mode)).all())
    days = []
    for i in range(13, -1, -1):
        d0 = (now - timedelta(days=i)).replace(hour=0, minute=0, second=0, microsecond=0)
        days.append({"date": d0.date().isoformat(),
                     "hackathons": count(Hackathon, Hackathon.created_at.between(d0, d0 + timedelta(days=1))),
                     "users": count(User, User.created_at.between(d0, d0 + timedelta(days=1)))})
    return {
        "users": count(User), "active_users": count(User, User.is_active.is_(True)),
        "hackathons": count(Hackathon, Hackathon.is_archived.is_(False)),
        "demo_hackathons": count(Hackathon, Hackathon.is_demo.is_(True)),
        "verified": count(Hackathon, Hackathon.verification_status == VerificationStatus.VERIFIED),
        "bookmarks": count(Bookmark), "applications": count(Application),
        "pending_submissions": count(OrganizerSubmission, OrganizerSubmission.status == SubmissionStatus.PENDING),
        "open_queue": count(AdminVerification, AdminVerification.status == QueueStatus.OPEN),
        "failed_ingestions_7d": count(IngestionLog, IngestionLog.status == "failed",
                                      IngestionLog.started_at >= now - timedelta(days=7)),
        "by_event_status": {getattr(k, "value", k): v for k, v in by_status.items()},
        "by_mode": {getattr(k, "value", k): v for k, v in by_mode.items()},
        "by_source": [{"source": n, "count": c} for n, c in by_source],
        "daily": days,
    }


# ----------------------------------------------------------- hackathons
@router.get("/hackathons", response_model=Page[HackathonDetail])
def admin_list(q: str | None = None, verification_status: VerificationStatus | None = None,
               archived: bool | None = None, needs_verification: bool | None = None,
               page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100), db: Session = Depends(get_db)):
    conds = []
    if q:
        conds.append(Hackathon.title.ilike(f"%{q}%"))
    if verification_status:
        conds.append(Hackathon.verification_status == verification_status)
    if archived is not None:
        conds.append(Hackathon.is_archived.is_(archived))
    if needs_verification is not None:
        conds.append(Hackathon.needs_verification.is_(needs_verification))
    total = db.scalar(select(func.count()).select_from(Hackathon).where(*conds)) or 0
    items = db.scalars(select(Hackathon).where(*conds).order_by(Hackathon.updated_at.desc())
                       .offset((page - 1) * page_size).limit(page_size)).unique().all()
    return {"items": items, "total": total, "page": page, "page_size": page_size,
            "pages": max(1, -(-total // page_size))}


@router.post("/hackathons", response_model=HackathonDetail, status_code=201)
def admin_create(data: HackathonIn, verified: bool = True, admin: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    h = create_hackathon(db, data, _source(db, MANUAL_SOURCE_KEY), changed_by=f"admin:{admin.id}",
                         verification_status=VerificationStatus.VERIFIED if verified else VerificationStatus.UNVERIFIED)
    if verified:
        h.last_verified_at = datetime.now(timezone.utc)
    url = str(data.official_url or data.registration_url or f"https://hackradar.local/manual/{h.id}")
    db.add(EventSource(hackathon_id=h.id, source_id=h.source_id, external_id=f"manual-{h.id}", source_url=url))
    db.commit()
    db.refresh(h)
    return h


@router.patch("/hackathons/{hid}", response_model=HackathonDetail)
def admin_update(hid: int, data: HackathonUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    h = _h(db, hid)
    changed = update_hackathon(db, h, data, changed_by=f"admin:{admin.id}")
    if "verification_status" in changed and h.verification_status == VerificationStatus.VERIFIED:
        h.last_verified_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(h)
    return h


@router.post("/hackathons/{hid}/verify", response_model=HackathonDetail)
def verify(hid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    h = _h(db, hid)
    update_hackathon(db, h, {"verification_status": VerificationStatus.VERIFIED}, changed_by=f"admin:{admin.id}")
    h.last_verified_at = datetime.now(timezone.utc)
    db.commit()
    return h


@router.post("/hackathons/{hid}/reject", response_model=HackathonDetail)
def reject(hid: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    h = _h(db, hid)
    update_hackathon(db, h, {"verification_status": VerificationStatus.REJECTED}, changed_by=f"admin:{admin.id}")
    h.is_archived = True  # rejected listings are hidden from the public site
    db.commit()
    return h


@router.post("/hackathons/{hid}/archive", response_model=HackathonDetail)
def archive(hid: int, archived: bool = True, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    h = _h(db, hid)
    if h.is_archived != archived:
        db.add(EventChangeHistory(hackathon_id=h.id, field_name="is_archived", old_value=str(h.is_archived),
                                  new_value=str(archived), changed_by=f"admin:{admin.id}"))
        h.is_archived = archived
    db.commit()
    return h


@router.delete("/hackathons/{hid}", status_code=204)
def delete(hid: int, db: Session = Depends(get_db)):
    db.delete(_h(db, hid))
    db.commit()
    return Response(status_code=204)


@router.get("/hackathons/{hid}/history", response_model=list[ChangeOut])
def history(hid: int, db: Session = Depends(get_db)):
    return db.scalars(select(EventChangeHistory).where(EventChangeHistory.hackathon_id == hid)
                      .order_by(EventChangeHistory.changed_at.desc())).all()


@router.post("/hackathons/{hid}/winners", response_model=WinnerOut, status_code=201)
def add_winner(hid: int, data: WinnerIn, verified: bool = False, db: Session = Depends(get_db)):
    h = _h(db, hid)
    project = None
    if data.project_name:
        project = EventProject(hackathon_id=h.id, name=data.project_name, summary=data.project_summary,
                               github_url=str(data.github_url) if data.github_url else None,
                               demo_url=str(data.demo_url) if data.demo_url else None, source_url=str(data.source_url))
        db.add(project)
        db.flush()
    w = EventWinner(hackathon_id=h.id, project_id=project.id if project else None, position=data.position,
                    team_name=data.team_name, prize_amount=data.prize_amount, prize_currency=data.prize_currency,
                    source_url=str(data.source_url), is_verified=verified,
                    verified_at=datetime.now(timezone.utc) if verified else None)
    db.add(w)
    db.commit()
    db.refresh(w)
    return w


@router.post("/winners/{wid}/verify", response_model=WinnerOut)
def verify_winner(wid: int, db: Session = Depends(get_db)):
    w = db.get(EventWinner, wid)
    if not w:
        raise HTTPException(404, "Winner not found")
    w.is_verified, w.verified_at = True, datetime.now(timezone.utc)
    db.commit()
    return w


@router.post("/status/refresh")
def refresh_statuses(db: Session = Depends(get_db)):
    return {"changed": notifications.refresh_all_statuses(db),
            "deadline_notifications": notifications.notify_deadlines(db)}


# ---------------------------------------------------- verification queue
@router.get("/verification", response_model=list[VerificationItemOut])
def queue(status: QueueStatus = QueueStatus.OPEN, kind: VerificationKind | None = None,
          db: Session = Depends(get_db)):
    q = select(AdminVerification).where(AdminVerification.status == status)
    if kind:
        q = q.where(AdminVerification.kind == kind)
    return db.scalars(q.order_by(AdminVerification.created_at.desc()).limit(200)).unique().all()


def merge_into(db: Session, dup: Hackathon, canonical: Hackathon, admin_id: int) -> None:
    for es in list(dup.event_sources):
        es.hackathon_id = canonical.id
    for model in (Bookmark, Application):
        existing = set(db.scalars(select(model.user_id).where(model.hackathon_id == canonical.id)))
        for row in db.scalars(select(model).where(model.hackathon_id == dup.id)).unique():
            if row.user_id in existing:
                db.delete(row)
            else:
                row.hackathon_id = canonical.id
    dup.is_archived = True
    db.add(EventChangeHistory(hackathon_id=dup.id, field_name="merged_into", new_value=str(canonical.id),
                              changed_by=f"admin:{admin_id}"))


@router.post("/verification/{vid}/resolve", response_model=VerificationItemOut)
def resolve(vid: int, data: ResolveIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    item = db.get(AdminVerification, vid)
    if not item or item.status != QueueStatus.OPEN:
        raise HTTPException(404, "Open verification item not found")
    h, now = item.hackathon, datetime.now(timezone.utc)
    if data.action == "merge":
        if not item.candidate:
            raise HTTPException(400, "Nothing to merge with")
        merge_into(db, h, item.candidate, admin.id)
        item.resolution = "merged"
    elif data.action == "keep_separate":
        item.resolution = "kept_separate"
    elif data.action == "verify":
        update_hackathon(db, h, {"verification_status": VerificationStatus.VERIFIED}, changed_by=f"admin:{admin.id}")
        h.last_verified_at = now
        item.resolution = "verified"
    elif data.action == "reject":
        update_hackathon(db, h, {"verification_status": VerificationStatus.REJECTED}, changed_by=f"admin:{admin.id}")
        h.is_archived = True
        item.resolution = "rejected"
    item.status = QueueStatus.DISMISSED if data.action == "dismiss" else QueueStatus.RESOLVED
    item.resolved_by, item.resolved_at = admin.id, now
    db.commit()
    db.refresh(item)
    return item


# ----------------------------------------------------------- submissions
@router.get("/submissions", response_model=list[SubmissionOut])
def submissions(status: SubmissionStatus = SubmissionStatus.PENDING, db: Session = Depends(get_db)):
    return db.scalars(select(OrganizerSubmission).where(OrganizerSubmission.status == status)
                      .order_by(OrganizerSubmission.created_at)).all()


@router.post("/submissions/{sid}/approve", response_model=SubmissionOut)
def approve_submission(sid: int, data: ReviewIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    sub = db.get(OrganizerSubmission, sid)
    if not sub or sub.status != SubmissionStatus.PENDING:
        raise HTTPException(404, "Pending submission not found")
    approve(db, sub, _source(db, "organizer_submission"), admin, data.notes)
    db.commit()
    return sub


@router.post("/submissions/{sid}/reject", response_model=SubmissionOut)
def reject_submission(sid: int, data: ReviewIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    sub = db.get(OrganizerSubmission, sid)
    if not sub or sub.status != SubmissionStatus.PENDING:
        raise HTTPException(404, "Pending submission not found")
    sub.status, sub.reviewed_by = SubmissionStatus.REJECTED, admin.id
    sub.reviewed_at, sub.review_notes = datetime.now(timezone.utc), data.notes
    db.commit()
    return sub


# --------------------------------------------------------------- sources
@router.get("/sources", response_model=list[SourceOut])
def sources(db: Session = Depends(get_db)):
    return db.scalars(select(Source).order_by(Source.ingestion_method, Source.name)).all()


@router.patch("/sources/{source_id}", response_model=SourceOut)
def update_source(source_id: int, data: SourceUpdate, db: Session = Depends(get_db)):
    s = db.get(Source, source_id)
    if not s:
        raise HTTPException(404, "Source not found")
    vals = data.model_dump(exclude_unset=True)
    if vals.get("is_enabled") and s.ingestion_method.value == "manual_only" and s.key not in (
            MANUAL_SOURCE_KEY, "organizer_submission"):
        raise HTTPException(400, "This source is manual-only; it has no authorized automated integration")
    for k, v in vals.items():
        setattr(s, k, v)
    db.commit()
    return s


@router.post("/sources/{source_id}/run", response_model=IngestionLogOut)
def run_source(source_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    s = db.get(Source, source_id)
    cls = REGISTRY.get(s.key) if s else None
    if not s or not cls:
        raise HTTPException(404, "No integration for this source")
    return cls(s).run(db, triggered_by=f"admin:{admin.id}")


@router.get("/ingestion-logs", response_model=list[IngestionLogOut])
def ingestion_logs(source_id: int | None = None, status: str | None = None, limit: int = Query(50, le=200),
                   db: Session = Depends(get_db)):
    q = select(IngestionLog)
    if source_id:
        q = q.where(IngestionLog.source_id == source_id)
    if status:
        q = q.where(IngestionLog.status == status)
    return db.scalars(q.order_by(IngestionLog.started_at.desc()).limit(limit)).all()


# ----------------------------------------------------------------- users
@router.get("/users", response_model=Page[UserOut])
def users(q: str | None = None, page: int = Query(1, ge=1), page_size: int = Query(25, le=100),
          db: Session = Depends(get_db)):
    conds = [User.email.ilike(f"%{q}%") | User.full_name.ilike(f"%{q}%")] if q else []
    total = db.scalar(select(func.count()).select_from(User).where(*conds)) or 0
    items = db.scalars(select(User).where(*conds).order_by(User.created_at.desc())
                       .offset((page - 1) * page_size).limit(page_size)).unique().all()
    return {"items": items, "total": total, "page": page, "page_size": page_size,
            "pages": max(1, -(-total // page_size))}


@router.patch("/users/{uid}", response_model=UserOut)
def update_user(uid: int, data: UserAdminUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404, "User not found")
    if u.id == admin.id and (data.role not in (None, "admin") or data.is_active is False):
        raise HTTPException(400, "You cannot demote or deactivate yourself")
    if data.role:
        u.role = db.scalar(select(Role).where(Role.name == data.role))
    if data.is_active is not None:
        u.is_active = data.is_active
    db.commit()
    db.refresh(u)
    return u
