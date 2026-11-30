"""HackRadar Partner Feed — a JSON feed format for organizers/platforms that
agree to share listings with HackRadar (partnership or written permission).

Source config:
{"feeds": [{"url": "https://localhost:8000/app/integrations/test_feed.json", "token_env": "PARTNER_ACME_TOKEN",
            "permission_note": "Partnership agreement 2026-03"}]}

Feed format (documented in README):
{"version": 1, "events": [{
   "id": "evt-123", "title": "...", "url": "...", "registration_url": "...",
   "organizer": "...", "summary": "<=280 chars", "registration_start": ISO8601,
   "registration_deadline": ISO8601, "start": ISO8601, "end": ISO8601, "timezone": "Asia/Kolkata",
   "mode": "online|offline|hybrid", "city": "...", "country": "...", "location": "...",
   "prize_pool": 10000, "currency": "USD", "team_min": 1, "team_max": 4, "eligibility": "...",
   "domains": ["artificial-intelligence"], "banner_url": "..."  # only if licensed to HackRadar
}]}
"""
from __future__ import annotations

import os
from typing import Any

import httpx

from app.integrations.base import BaseIntegration, IntegrationNotConfigured
from app.integrations.domain_map import map_domains
from app.models import IngestionMethod
from app.services.normalize import ensure_aware


def _iso(v, tz):
    from datetime import datetime
    if not v:
        return None
    return ensure_aware(datetime.fromisoformat(str(v).replace("Z", "+00:00")), tz)


class PartnerFeedIntegration(BaseIntegration):
    key = "partner_feeds"
    name = "Partner JSON feeds"
    method = IngestionMethod.AUTHORIZED_FEED

    def check_configured(self) -> None:
        if not (self.source.config or {}).get("feeds"):
            raise IntegrationNotConfigured("No partner feeds configured")

    def fetch(self, client: httpx.Client):
        for feed in self.source.config["feeds"]:
            headers = {}
            if feed.get("token_env"):
                token = os.getenv(feed["token_env"])
                if not token:
                    raise IntegrationNotConfigured(f"env var {feed['token_env']} not set")
                headers["Authorization"] = f"Bearer {token}"
            resp = client.get(feed["url"], headers=headers)
            resp.raise_for_status()
            body = resp.json()
            if body.get("version") != 1:
                raise ValueError(f"unsupported partner feed version: {body.get('version')}")
            for e in body.get("events", []):
                yield {**e, "_feed_url": feed["url"]}

    def normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        tz = raw.get("timezone") or "UTC"
        domains = raw.get("domains") or map_domains(raw.get("title"), " ".join(raw.get("tags", [])))
        return {
            "external_id": str(raw["id"]),
            "source_url": raw.get("url") or raw["_feed_url"],
            "title": raw.get("title", ""),
            "description": (raw.get("summary") or "")[:280] or None,
            "organizer_name": raw.get("organizer"),
            "official_url": raw.get("url"),
            "registration_url": raw.get("registration_url") or raw.get("url"),
            "banner_url": raw.get("banner_url"),
            "registration_start": _iso(raw.get("registration_start"), tz),
            "registration_deadline": _iso(raw.get("registration_deadline"), tz),
            "event_start": _iso(raw.get("start"), tz),
            "event_end": _iso(raw.get("end"), tz),
            "timezone": tz,
            "participation_mode": raw.get("mode") or "unknown",
            "location": raw.get("location"),
            "city": raw.get("city"),
            "country": raw.get("country"),
            "prize_pool": raw.get("prize_pool"),
            "prize_currency": raw.get("currency"),
            "team_min_size": raw.get("team_min"),
            "team_max_size": raw.get("team_max"),
            "eligibility": raw.get("eligibility"),
            "domains": domains,
        }
