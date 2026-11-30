"""Duplicate detection.

Outcomes:
  * definite  -> safe to attach the incoming listing to the existing canonical event
  * uncertain -> create separately and send the pair to the admin verification queue
  * none      -> new event
Uncertain matches are never merged automatically.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from urllib.parse import urlsplit

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Hackathon
from app.services.normalize import normalize_name, normalize_title, normalize_url

DEFINITE = "definite"
UNCERTAIN = "uncertain"
NONE = "none"


@dataclass
class Candidate:
    title: str
    organizer_name: str | None = None
    official_url: str | None = None
    registration_url: str | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None


@dataclass
class MatchResult:
    outcome: str
    hackathon: Hackathon | None = None
    score: float = 0.0
    reason: str = ""


def title_similarity(a: str, b: str) -> float:
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return 0.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    jacc = len(ta & tb) / len(ta | tb)
    return round(max(seq, jacc), 4)


def _dates_close(a: datetime | None, b: datetime | None, days: int = 2) -> bool | None:
    if a is None or b is None:
        return None
    return abs(a - b) <= timedelta(days=days)


def score_pair(c: Candidate, h: Hackathon) -> tuple[float, list[str]]:
    reasons: list[str] = []
    reg_c, reg_h = normalize_url(c.registration_url), h.registration_url_normalized
    off_c, off_h = normalize_url(c.official_url), h.official_url_normalized
    if reg_c and reg_c == reg_h:
        return 1.0, ["identical registration URL"]
    if off_c and off_c == off_h and urlsplit(off_c).path not in ("", "/"):  # an event page, not a homepage
        return 1.0, ["identical official event URL"]

    sim = title_similarity(c.title, h.title)
    score = sim
    reasons.append(f"title similarity {sim:.2f}")
    corroborated = False

    if c.organizer_name and h.organizer:
        org_match = normalize_name(c.organizer_name) == h.organizer.normalized_name
        score += 0.1 if org_match else -0.15
        corroborated |= org_match
        reasons.append("same organizer" if org_match else "different organizer")

    dc = _dates_close(c.event_start, h.event_start)
    if dc is True:
        score += 0.15
        corroborated = True
        reasons.append("event start within 2 days")
    elif dc is False:
        score -= 0.35
        reasons.append("event dates differ")

    if off_c and off_c == off_h:
        score += 0.05
        corroborated = True
        reasons.append("same official website")
    score = max(0.0, min(score, 1.0))
    # A title match alone is never enough for an automatic merge.
    if not corroborated:
        score = min(score, 0.89)
    return round(score, 4), reasons


def find_match(db: Session, c: Candidate, exclude_id: int | None = None) -> MatchResult:
    reg, off = normalize_url(c.registration_url), normalize_url(c.official_url)
    norm = normalize_title(c.title)
    first_word = norm.split()[0] if norm else ""

    conds = []
    if reg:
        conds.append(Hackathon.registration_url_normalized == reg)
    if off:
        conds.append(Hackathon.official_url_normalized == off)
    if first_word:
        conds.append(Hackathon.normalized_title.like(f"%{first_word}%"))
    if not conds:
        return MatchResult(NONE)

    q = select(Hackathon).where(or_(*conds), Hackathon.is_archived.is_(False)).limit(200)
    if c.event_start:
        q = q.where(or_(Hackathon.event_start.is_(None),
                        Hackathon.event_start.between(c.event_start - timedelta(days=60),
                                                      c.event_start + timedelta(days=60))))
    best: MatchResult = MatchResult(NONE)
    for h in db.scalars(q).unique():
        if exclude_id and h.id == exclude_id:
            continue
        s, reasons = score_pair(c, h)
        if s > best.score:
            best = MatchResult(NONE, h, s, "; ".join(reasons))

    if best.score >= 0.9:
        best.outcome = DEFINITE
    elif best.score >= 0.7:
        best.outcome = UNCERTAIN
    else:
        best = MatchResult(NONE, None, best.score, best.reason)
    return best
