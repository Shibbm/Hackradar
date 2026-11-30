from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import (
    Application, Bookmark, Hackathon, Notification, OrganizerSubmission, User, UserPreference,
)
from app.schemas import (
    ApplicationIn, ApplicationOut, ApplicationUpdate, BookmarkOut, HackathonCard, HackathonIn,
    NotificationOut, PreferencesIO, ProfileUpdate, SubmissionOut, UserOut,
)
from app.services.recommendations import recommend

router = APIRouter(prefix="/api/me", tags=["me"])


def _hackathon_or_404(db: Session, hid: int) -> Hackathon:
    h = db.get(Hackathon, hid)
    if not h or h.is_archived:
        raise HTTPException(404, "Hackathon not found")
    return h


# ----------------------------------------------------------- profile
@router.patch("/profile", response_model=UserOut)
def update_profile(data: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(user, k, str(v) if k == "avatar_url" and v else v)
    db.commit()
    return user


@router.get("/preferences", response_model=PreferencesIO)
def get_prefs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.preferences is None:
        user.preferences = UserPreference(skills=[], preferred_domains=[], preferred_locations=[], preferred_modes=[])
        db.commit()
    return user.preferences


@router.put("/preferences", response_model=PreferencesIO)
def put_prefs(data: PreferencesIO, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = user.preferences or UserPreference(user_id=user.id)
    vals = data.model_dump(mode="json")
    vals["skills"] = sorted({s.strip()[:40] for s in vals["skills"] if s.strip()})
    for k, v in vals.items():
        setattr(p, k, v)
    user.preferences = p
    db.commit()
    return p


# ---------------------------------------------------------- bookmarks
@router.get("/bookmarks", response_model=list[BookmarkOut])
def bookmarks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Bookmark).join(Hackathon).where(Bookmark.user_id == user.id,
                                                             Hackathon.is_archived.is_(False))
                      .order_by(Bookmark.created_at.desc())).unique().all()


@router.get("/bookmarks/ids", response_model=list[int])
def bookmark_ids(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Bookmark.hackathon_id).where(Bookmark.user_id == user.id)))


@router.post("/bookmarks/{hackathon_id}", status_code=201)
def add_bookmark(hackathon_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _hackathon_or_404(db, hackathon_id)
    db.add(Bookmark(user_id=user.id, hackathon_id=hackathon_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return {"bookmarked": True}


@router.delete("/bookmarks/{hackathon_id}", status_code=204)
def remove_bookmark(hackathon_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    b = db.scalar(select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.hackathon_id == hackathon_id))
    if b:
        db.delete(b)
        db.commit()
    return Response(status_code=204)


# -------------------------------------------------------- applications
@router.get("/applications", response_model=list[ApplicationOut])
def applications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Application).where(Application.user_id == user.id)
                      .order_by(Application.updated_at.desc())).unique().all()


@router.post("/applications", response_model=ApplicationOut, status_code=201)
def create_application(data: ApplicationIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _hackathon_or_404(db, data.hackathon_id)
    if db.scalar(select(Application.id).where(Application.user_id == user.id,
                                              Application.hackathon_id == data.hackathon_id)):
        raise HTTPException(409, "You are already tracking this hackathon")
    vals = data.model_dump()
    vals["project_url"] = str(vals["project_url"]) if vals["project_url"] else None
    app_ = Application(user_id=user.id, **vals)
    db.add(app_)
    db.commit()
    db.refresh(app_)
    return app_


@router.patch("/applications/{app_id}", response_model=ApplicationOut)
def update_application(app_id: int, data: ApplicationUpdate, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    a = db.get(Application, app_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Application not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(a, k, str(v) if k == "project_url" and v else v)
    db.commit()
    db.refresh(a)
    return a


@router.delete("/applications/{app_id}", status_code=204)
def delete_application(app_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.get(Application, app_id)
    if not a or a.user_id != user.id:
        raise HTTPException(404, "Application not found")
    db.delete(a)
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------- notifications
@router.get("/notifications", response_model=list[NotificationOut])
def notifications(unread_only: bool = False, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        q = q.where(Notification.is_read.is_(False))
    return db.scalars(q.order_by(Notification.created_at.desc()).limit(100)).all()


@router.post("/notifications/read-all", status_code=204)
def read_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id).values(is_read=True))
    db.commit()
    return Response(status_code=204)


@router.post("/notifications/{nid}/read", status_code=204)
def read_one(nid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.id == nid)
               .values(is_read=True))
    db.commit()
    return Response(status_code=204)


# --------------------------------------------------- calendar & recs
def _ics_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


@router.get("/calendar.ics", response_class=Response)
def saved_calendar(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Saved events as an iCalendar file to import into Google/Apple/Outlook calendars."""
    fmt = "%Y%m%dT%H%M%SZ"
    now = datetime.now(timezone.utc).strftime(fmt)
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HackRadar//Saved Events//EN", "CALSCALE:GREGORIAN"]
    rows = db.scalars(select(Bookmark).where(Bookmark.user_id == user.id)).unique().all()
    for b in rows:
        h = b.hackathon
        url = h.registration_url or h.official_url or ""
        if h.event_start:
            lines += ["BEGIN:VEVENT", f"UID:hackradar-{h.id}@hackradar", f"DTSTAMP:{now}",
                      f"DTSTART:{h.event_start.strftime(fmt)}",
                      f"DTEND:{(h.event_end or h.event_start).strftime(fmt)}",
                      f"SUMMARY:{_ics_escape(('[DEMO] ' if h.is_demo else '') + h.title)}",
                      f"URL:{url}", "END:VEVENT"]
        if h.registration_deadline:
            d = h.registration_deadline.strftime(fmt)
            lines += ["BEGIN:VEVENT", f"UID:hackradar-{h.id}-deadline@hackradar", f"DTSTAMP:{now}",
                      f"DTSTART:{d}", f"DTEND:{d}",
                      f"SUMMARY:{_ics_escape('Registration deadline: ' + h.title)}", f"URL:{url}",
                      "BEGIN:VALARM", "TRIGGER:-P1D", "ACTION:DISPLAY", "DESCRIPTION:Deadline tomorrow",
                      "END:VALARM", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return Response("\r\n".join(lines) + "\r\n", media_type="text/calendar",
                    headers={"Content-Disposition": 'attachment; filename="hackradar-saved.ics"'})


@router.get("/recommendations")
def recommendations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"hackathon": HackathonCard.model_validate(h), "reasons": why} for h, why in recommend(db, user)]


# ---------------------------------------------------- submissions
@router.post("/submissions", response_model=SubmissionOut, status_code=201)
def submit_event(data: HackathonIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    pending = db.scalar(select(OrganizerSubmission.id).where(OrganizerSubmission.submitted_by == user.id,
                                                             OrganizerSubmission.status == "pending").limit(20)
                        .offset(9))
    if pending:
        raise HTTPException(429, "Too many pending submissions; wait for review")
    sub = OrganizerSubmission(submitted_by=user.id, payload=data.model_dump(mode="json"))
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.get("/submissions", response_model=list[SubmissionOut])
def my_submissions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(OrganizerSubmission).where(OrganizerSubmission.submitted_by == user.id)
                      .order_by(OrganizerSubmission.created_at.desc())).all()
