"""Centralized event classification.

Registration status and event status are computed independently. Registration
is never inferred from event dates.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.models import EventStatus, RegistrationStatus


@dataclass(frozen=True)
class Classification:
    registration_status: RegistrationStatus
    event_status: EventStatus
    needs_verification: bool
    reasons: tuple[str, ...] = ()


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        raise ValueError("Status engine requires timezone-aware datetimes")
    return dt.astimezone(timezone.utc)


def classify_registration(registration_start: datetime | None, registration_deadline: datetime | None,
                          now: datetime, closing_soon_days: int = 3) -> tuple[RegistrationStatus, str | None]:
    start, deadline = _aware(registration_start), _aware(registration_deadline)
    if start and deadline and start > deadline:
        return RegistrationStatus.UNKNOWN, "registration_start is after registration_deadline"
    if start and now < start:
        return RegistrationStatus.NOT_OPEN, None
    if deadline is None:
        # Without a deadline we cannot say registration is open, even if the event is in the future.
        return RegistrationStatus.UNKNOWN, "registration deadline missing"
    if now > deadline:
        return RegistrationStatus.CLOSED, None
    # Registration window is open: either start has passed, or the source published only a
    # deadline (a registration date, not an event date).
    if deadline - now <= timedelta(days=closing_soon_days):
        return RegistrationStatus.CLOSING_SOON, None
    return RegistrationStatus.OPEN, None


def classify_event(event_start: datetime | None, event_end: datetime | None,
                   now: datetime) -> tuple[EventStatus, str | None]:
    start, end = _aware(event_start), _aware(event_end)
    if start and end and end < start:
        return EventStatus.UNKNOWN, "event_end is before event_start"
    if start is None:
        if end and now > end:
            return EventStatus.COMPLETED, None
        return EventStatus.UNKNOWN, "event start date missing"
    if now < start:
        return EventStatus.UPCOMING, None
    if end is None:
        return EventStatus.UNKNOWN, "event end date missing"
    if now <= end:
        return EventStatus.ONGOING, None
    return EventStatus.COMPLETED, None


def classify(*, registration_start=None, registration_deadline=None, event_start=None, event_end=None,
             now: datetime | None = None, closing_soon_days: int = 3) -> Classification:
    now = _aware(now) if now else datetime.now(timezone.utc)
    reg, reg_reason = classify_registration(registration_start, registration_deadline, now, closing_soon_days)
    evt, evt_reason = classify_event(event_start, event_end, now)

    # Registration can't still be open once the event is over.
    if evt == EventStatus.COMPLETED and reg in (RegistrationStatus.OPEN, RegistrationStatus.CLOSING_SOON,
                                                RegistrationStatus.UNKNOWN):
        reg, reg_reason = RegistrationStatus.CLOSED, None

    reasons = tuple(r for r in (reg_reason, evt_reason) if r)
    needs = reg == RegistrationStatus.UNKNOWN or evt == EventStatus.UNKNOWN
    return Classification(reg, evt, needs, reasons)


def apply_to(hackathon, now: datetime | None = None, closing_soon_days: int = 3) -> bool:
    """Update a Hackathon's statuses in place. Returns True when anything changed."""
    c = classify(registration_start=hackathon.registration_start,
                 registration_deadline=hackathon.registration_deadline,
                 event_start=hackathon.event_start, event_end=hackathon.event_end,
                 now=now, closing_soon_days=closing_soon_days)
    changed = (hackathon.registration_status != c.registration_status
               or hackathon.event_status != c.event_status
               or hackathon.needs_verification != c.needs_verification)
    hackathon.registration_status = c.registration_status
    hackathon.event_status = c.event_status
    hackathon.needs_verification = c.needs_verification
    return changed
