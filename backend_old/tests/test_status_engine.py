from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.models import EventStatus as E, RegistrationStatus as R
from app.services.status_engine import classify

NOW = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)
D = timedelta(days=1)


@pytest.mark.parametrize("start,deadline,expected", [
    (NOW + D, NOW + 10 * D, R.NOT_OPEN),
    (NOW - D, NOW + 10 * D, R.OPEN),
    (NOW - D, NOW + 3 * D + timedelta(minutes=1), R.OPEN),
    (NOW - D, NOW + 3 * D, R.CLOSING_SOON),
    (NOW - D, NOW + timedelta(hours=2), R.CLOSING_SOON),
    (NOW - 10 * D, NOW - timedelta(seconds=1), R.CLOSED),
    (None, NOW + 10 * D, R.OPEN),  # deadline-only listing
    (None, None, R.UNKNOWN),
    (NOW - D, None, R.UNKNOWN),
    (NOW + 5 * D, NOW + D, R.UNKNOWN),  # inverted window
])
def test_registration(start, deadline, expected):
    c = classify(registration_start=start, registration_deadline=deadline, event_start=NOW + 30 * D,
                 event_end=NOW + 31 * D, now=NOW)
    assert c.registration_status == expected


@pytest.mark.parametrize("start,end,expected", [
    (NOW + D, NOW + 2 * D, E.UPCOMING),
    (NOW - D, NOW + D, E.ONGOING),
    (NOW - 3 * D, NOW - D, E.COMPLETED),
    (None, None, E.UNKNOWN),
    (NOW - D, None, E.UNKNOWN),
    (NOW + D, None, E.UPCOMING),
    (NOW + 2 * D, NOW + D, E.UNKNOWN),
])
def test_event(start, end, expected):
    assert classify(event_start=start, event_end=end, now=NOW).event_status == expected


def test_future_event_without_registration_dates_is_not_open():
    c = classify(event_start=NOW + 30 * D, event_end=NOW + 31 * D, now=NOW)
    assert c.event_status == E.UPCOMING
    assert c.registration_status == R.UNKNOWN
    assert c.needs_verification is True


def test_statuses_are_independent():
    c = classify(registration_start=NOW - 10 * D, registration_deadline=NOW - D,
                 event_start=NOW + 5 * D, event_end=NOW + 6 * D, now=NOW)
    assert (c.registration_status, c.event_status) == (R.CLOSED, E.UPCOMING)


def test_completed_event_closes_registration():
    c = classify(registration_deadline=None, event_start=NOW - 5 * D, event_end=NOW - 4 * D, now=NOW)
    assert c.registration_status == R.CLOSED


def test_timezone_aware():
    # Deadline 23:59 in Kolkata on Jun 15 == 18:29 UTC -> still open at 12:00 UTC, closing soon.
    dl = datetime(2026, 6, 15, 23, 59, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert classify(registration_deadline=dl, now=NOW).registration_status == R.CLOSING_SOON
    # Same wall-clock time in Los Angeles was an earlier UTC instant... check a passed one:
    past = datetime(2026, 6, 15, 4, 0, tzinfo=ZoneInfo("America/Los_Angeles"))  # 11:00 UTC
    assert classify(registration_deadline=past, now=NOW).registration_status == R.CLOSED


def test_naive_datetimes_rejected():
    with pytest.raises(ValueError):
        classify(registration_deadline=datetime(2026, 7, 1), now=NOW)
