from datetime import datetime, timedelta, timezone

from app.schemas import HackathonIn
from app.services import dedupe
from app.services.hackathons import create_hackathon
from app.services.normalize import normalize_title, normalize_url

START = datetime(2027, 3, 1, 9, tzinfo=timezone.utc)


def test_normalize_url():
    assert normalize_url("http://www.Devpost.com/Event/?utm_source=x&b=2&a=1#top") == "https://devpost.com/Event?a=1&b=2"
    assert normalize_url("example.com/path/") == "https://example.com/path"
    assert normalize_url(None) is None


def test_normalize_title():
    assert normalize_title("The HACK-A-THON 2nd Edition!") == "hackathon 2"
    assert normalize_title("Smart India Hackathon 2026") == "smart india hackathon 2026"


def _mk(db, source, **kw):
    base = dict(title="Smart India Hackathon 2027", organizer_name="Ministry of Education",
                registration_url="https://sih.example.org/register", event_start=START,
                event_end=START + timedelta(days=1), registration_deadline=START - timedelta(days=10))
    base.update(kw)
    h = create_hackathon(db, HackathonIn(**base), source("manual"), changed_by="test")
    db.commit()
    return h


def test_exact_url_is_definite(db, source):
    h = _mk(db, source)
    m = dedupe.find_match(db, dedupe.Candidate(title="Totally different name",
                                               registration_url="http://www.sih.example.org/register/?utm_campaign=a"))
    assert m.outcome == dedupe.DEFINITE and m.hackathon.id == h.id


def test_same_title_org_and_dates_is_definite(db, source):
    _mk(db, source)
    m = dedupe.find_match(db, dedupe.Candidate(title="Smart India Hackathon 2027!", organizer_name="Ministry of Education",
                                               event_start=START + timedelta(hours=5)))
    assert m.outcome == dedupe.DEFINITE


def test_similar_title_without_corroboration_is_uncertain(db, source):
    _mk(db, source)
    m = dedupe.find_match(db, dedupe.Candidate(title="Smart India Hackathon 2027 Grand Finale"))
    assert m.outcome == dedupe.UNCERTAIN


def test_same_title_different_dates_is_not_merged(db, source):
    _mk(db, source)
    m = dedupe.find_match(db, dedupe.Candidate(title="Smart India Hackathon 2027", organizer_name="Someone Else",
                                               event_start=START + timedelta(days=40)))
    assert m.outcome != dedupe.DEFINITE


def test_unrelated_is_none(db, source):
    _mk(db, source)
    m = dedupe.find_match(db, dedupe.Candidate(title="Quantum Computing Jam", event_start=START))
    assert m.outcome == dedupe.NONE
