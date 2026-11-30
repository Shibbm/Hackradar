"""Personalized discovery.

The default recommender is deterministic and free: it scores open/upcoming
events by overlap with the user's preferred domains, skills, locations and
modes. An AI provider can be plugged in later via `AIProvider`, but it is only
used when AI_PROVIDER and AI_API_KEY are explicitly configured.
"""
from __future__ import annotations

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.integrations.domain_map import map_domains
from app.models import EventStatus, Hackathon, RegistrationStatus, User


class AIProvider(Protocol):
    def summarize(self, text: str) -> str: ...
    def rank(self, profile: dict, events: list[dict]) -> list[int]: ...


def ai_enabled() -> bool:
    return bool(settings.AI_PROVIDER and settings.AI_API_KEY)


def score(h: Hackathon, prefs) -> tuple[float, list[str]]:
    s, why = 0.0, []
    domains = {d.slug for d in h.domains}
    pref_domains = set(prefs.preferred_domains or [])
    skill_domains = set(map_domains(" ".join(prefs.skills or [])))
    if overlap := domains & pref_domains:
        s += 3 * len(overlap)
        why.append("matches your domains")
    if domains & skill_domains:
        s += 1.5
        why.append("fits your skills")
    if prefs.preferred_modes and h.participation_mode.value in prefs.preferred_modes:
        s += 1
        why.append(f"{h.participation_mode.value}")
    locs = [l.lower() for l in prefs.preferred_locations or []]
    if locs and any(l in f"{h.city or ''} {h.country or ''} {h.location or ''}".lower() for l in locs):
        s += 1.5
        why.append("near your preferred location")
    if h.registration_status == RegistrationStatus.CLOSING_SOON:
        s += 0.5
    if h.verification_status.value == "verified":
        s += 0.5
    return s, why


def recommend(db: Session, user: User, limit: int = 12):
    prefs = user.preferences
    if prefs is None:
        return []
    candidates = db.scalars(select(Hackathon).where(
        Hackathon.is_archived.is_(False),
        Hackathon.event_status.in_([EventStatus.UPCOMING, EventStatus.ONGOING]),
        Hackathon.registration_status.in_([RegistrationStatus.OPEN, RegistrationStatus.CLOSING_SOON,
                                           RegistrationStatus.NOT_OPEN])).limit(500)).unique().all()
    ranked = sorted(((score(h, prefs), h) for h in candidates), key=lambda x: -x[0][0])
    return [(h, why) for (sc, why), h in ranked if sc > 0][:limit]
