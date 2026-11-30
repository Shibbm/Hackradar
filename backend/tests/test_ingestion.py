"""Ingestion tests. Network is replaced by httpx.MockTransport serving local fixtures;
these tests verify parsing and the pipeline, not live availability of any source."""
import json
from pathlib import Path

import httpx
from sqlalchemy import func, select

from app.core.config import settings
from app.integrations import REGISTRY
from app.integrations.ical_feed import ICalFeedIntegration
from app.integrations.kaggle import KaggleIntegration, parse_reward
from app.models import AdminVerification, EventSource, Hackathon, RegistrationStatus

ICS = (Path(__file__).parent / "fixtures" / "feed.ics").read_bytes()


def _ical(db, source, body=ICS, status=200):
    src = source("ical_feeds")
    src.config = {"feeds": [{"url": "https://college.example.edu/feed.ics", "organizer": "Test College ACM",
                             "country": "India"}]}
    db.commit()
    transport = httpx.MockTransport(lambda req: httpx.Response(status, content=body))
    return ICalFeedIntegration(src, client=httpx.Client(transport=transport)), src


def test_ical_ingest_creates_and_validates(db, source):
    integ, src = _ical(db, source)
    log = integ.run(db, triggered_by="test")
    assert log.fetched_count == 3
    assert log.created_count == 2
    assert log.error_count == 1 and "title" in log.errors[0]  # "X" fails min_length validation
    assert log.status == "partial"
    assert src.last_checked_at is not None and src.last_success_at is not None

    h = db.scalar(select(Hackathon).where(Hackathon.title == "CodeStorm AI Hackathon 2030"))
    assert h.organizer.name == "Test College ACM"
    assert h.timezone == "Asia/Kolkata"
    assert h.event_start.isoformat() == "2030-03-10T03:30:00+00:00"
    assert h.registration_status == RegistrationStatus.NOT_OPEN
    assert h.participation_mode.value == "offline"
    assert float(h.prize_pool) == 200000 and h.prize_currency == "INR"
    assert {d.slug for d in h.domains} >= {"artificial-intelligence", "web-development"}
    assert h.event_sources[0].source_url == "https://college.example.edu/codestorm"

    other = db.scalar(select(Hackathon).where(Hackathon.title == "Open Hardware Night"))
    assert other.registration_status == RegistrationStatus.UNKNOWN  # no registration data -> never guessed
    assert other.participation_mode.value == "online"
    assert db.scalar(select(func.count()).select_from(AdminVerification)
                     .where(AdminVerification.hackathon_id == other.id)) == 1


def test_ical_rerun_is_idempotent_and_updates(db, source):
    integ, _ = _ical(db, source)
    integ.run(db)
    log2 = integ.run(db)
    assert (log2.created_count, log2.updated_count) == (0, 0)

    changed = ICS.replace(b"SUMMARY:CodeStorm AI Hackathon 2030", b"SUMMARY:CodeStorm AI Hackathon 2030 (Rescheduled)") \
                 .replace(b"20300311T180000", b"20300312T180000")
    integ3, _ = _ical(db, source, body=changed)
    log3 = integ3.run(db)
    assert log3.updated_count == 1
    assert db.scalar(select(func.count()).select_from(Hackathon)) == 2


def test_fetch_failure_is_logged_not_faked(db, source):
    integ, src = _ical(db, source, status=503)
    log = integ.run(db)
    assert log.status == "failed" and "503" in log.errors[0]
    assert src.last_error and src.last_checked_at
    assert db.scalar(select(func.count()).select_from(Hackathon)) == 0


def test_cross_source_duplicate_attaches(db, source, client, admin_headers):
    integ, _ = _ical(db, source)
    integ.run(db)
    # Same event entered manually with the identical official/registration URL -> definite dupe on next feed.
    h = db.scalar(select(Hackathon).where(Hackathon.title.like("CodeStorm%")))
    assert len(h.event_sources) == 1
    src2 = source("partner_feeds")
    from app.integrations.partner_feed import PartnerFeedIntegration
    body = {"version": 1, "events": [{"id": "p-9", "title": "CodeStorm AI Hackathon", "url": "https://college.example.edu/codestorm",
                                      "start": "2030-03-10T09:00:00", "end": "2030-03-11T18:00:00", "timezone": "Asia/Kolkata"}]}
    src2.config = {"feeds": [{"url": "https://partner.example/feed.json"}]}
    db.commit()
    t = httpx.MockTransport(lambda r: httpx.Response(200, json=body))
    log = PartnerFeedIntegration(src2, client=httpx.Client(transport=t)).run(db)
    assert log.duplicate_count == 1 and log.created_count == 0
    db.refresh(h)
    assert len(h.event_sources) == 2


def test_manual_only_source_is_skipped(db, source):
    src = source("devpost")
    log = REGISTRY["devpost"](src).run(db)
    assert log.status == "skipped" and "manual-only" in log.errors[0]


def test_kaggle_not_configured(db, source, monkeypatch):
    monkeypatch.setattr(settings, "KAGGLE_USERNAME", None)
    log = KaggleIntegration(source("kaggle")).run(db)
    assert log.status == "failed" and "not set" in log.errors[0]


def test_kaggle_normalization(db, source, monkeypatch):
    monkeypatch.setattr(settings, "KAGGLE_USERNAME", "u")
    monkeypatch.setattr(settings, "KAGGLE_KEY", "k")
    page1 = [{"ref": "https://www.kaggle.com/competitions/demo-comp", "title": "Demo Forecasting Challenge",
              "url": "https://www.kaggle.com/competitions/demo-comp", "organizationName": "Example Org",
              "category": "Featured", "reward": "$25,000", "deadline": "2031-01-15T23:59:00Z",
              "enabledDate": "2030-10-01T00:00:00Z", "newEntrantDeadline": "2031-01-08T23:59:00Z",
              "tags": [{"name": "tabular"}], "maxTeamSize": 5},
             {"ref": "knowledge-comp", "title": "Learn Comp", "category": "Getting Started", "reward": "Knowledge",
              "deadline": "2031-06-01T00:00:00Z", "enabledDate": "2030-01-01T00:00:00Z"}]
    calls = []

    def handler(req):
        calls.append(req)
        assert req.headers["Authorization"].startswith("Basic ")
        return httpx.Response(200, content=json.dumps(page1 if req.url.params["page"] == "1" else []))
    log = KaggleIntegration(source("kaggle"), client=httpx.Client(transport=httpx.MockTransport(handler))).run(db)
    assert log.created_count == 2, log.errors
    h = db.scalar(select(Hackathon).where(Hackathon.title == "Demo Forecasting Challenge"))
    assert float(h.prize_pool) == 25000 and h.prize_currency == "USD"
    assert h.registration_deadline.isoformat().startswith("2031-01-08")
    assert h.team_max_size == 5
    learn = db.scalar(select(Hackathon).where(Hackathon.title == "Learn Comp"))
    assert learn.prize_pool is None and learn.prize_details == "Knowledge"
    assert learn.registration_url == "https://www.kaggle.com/competitions/knowledge-comp"


def test_parse_reward():
    assert parse_reward("$1,000,000") == ("1000000", "USD")
    assert parse_reward("Swag") == (None, None)
    assert parse_reward("5000 EUR") == ("5000", "EUR")


def test_admin_run_endpoint(client, admin_headers, db, source):
    src = source("devpost")
    r = client.post(f"/api/admin/sources/{src.id}/run", headers=admin_headers)
    assert r.status_code == 200 and r.json()["status"] == "skipped"
    r = client.patch(f"/api/admin/sources/{src.id}", json={"is_enabled": True}, headers=admin_headers)
    assert r.status_code == 400  # manual-only cannot be enabled for automation
    assert db.scalar(select(func.count()).select_from(EventSource)) == 0
