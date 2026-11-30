"""Kaggle competitions via Kaggle's official public API.

Kaggle documents an authenticated REST API (the same one used by the official
`kaggle` CLI: https://github.com/Kaggle/kaggle-api). Requests use the account's
API username + key (Settings -> API -> Create New Token), provided through the
KAGGLE_USERNAME / KAGGLE_KEY environment variables. Usage is subject to
Kaggle's Terms of Use. If credentials are absent the run is recorded as failed
with a clear "not configured" error — nothing is faked.

Field handling is defensive because Kaggle may rename fields between API
versions. Verify against a live response after configuring credentials.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.config import settings
from app.integrations.base import BaseIntegration, IntegrationNotConfigured
from app.integrations.domain_map import map_domains
from app.models import IngestionMethod

API = "https://www.kaggle.com/api/v1/competitions/list"
RELEVANT_CATEGORIES = {"featured", "research", "community", "playground", "gettingstarted", "analytics"}


def _get(raw: dict, *names):
    for n in names:
        if raw.get(n) not in (None, ""):
            return raw[n]
    return None


def _parse_dt(v) -> datetime | None:
    if not v:
        return None
    try:
        dt = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def parse_reward(reward: str | None) -> tuple[str | None, str | None]:
    """'$50,000' -> ('50000', 'USD'); 'Knowledge' / 'Swag' -> (None, None)."""
    if not reward:
        return None, None
    m = re.search(r"([$€£₹])\s?([\d,]+(?:\.\d+)?)", str(reward))
    if not m:
        m2 = re.search(r"([\d,]+(?:\.\d+)?)\s*(USD|EUR|GBP|INR)", str(reward), re.I)
        if not m2:
            return None, None
        return m2.group(1).replace(",", ""), m2.group(2).upper()
    cur = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}[m.group(1)]
    return m.group(2).replace(",", ""), cur


class KaggleIntegration(BaseIntegration):
    key = "kaggle"
    name = "Kaggle Competitions"
    website = "https://www.kaggle.com/competitions"
    method = IngestionMethod.OFFICIAL_API
    max_pages = 5

    def check_configured(self) -> None:
        if not (settings.KAGGLE_USERNAME and settings.KAGGLE_KEY):
            raise IntegrationNotConfigured("KAGGLE_USERNAME and KAGGLE_KEY are not set")

    def fetch(self, client: httpx.Client):
        auth = (settings.KAGGLE_USERNAME, settings.KAGGLE_KEY)
        for page in range(1, self.max_pages + 1):
            resp = client.get(API, params={"page": page}, auth=auth)
            resp.raise_for_status()
            data = resp.json()
            items = data if isinstance(data, list) else data.get("competitions", [])
            if not items:
                break
            for item in items:
                cat = str(_get(item, "category") or "").lower().replace(" ", "")
                if not cat or cat in RELEVANT_CATEGORIES:
                    yield item

    def normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        ref = str(_get(raw, "ref", "id", "competitionRef") or "").strip()
        url = _get(raw, "url")
        if ref and not url:
            url = f"https://www.kaggle.com/competitions/{ref.rsplit('/', 1)[-1]}"
        if url and url.startswith("/"):
            url = "https://www.kaggle.com" + url
        reward = _get(raw, "reward")
        amount, currency = parse_reward(reward)
        tags = _get(raw, "tags") or []
        tag_text = " ".join(t.get("name", "") if isinstance(t, dict) else str(t) for t in tags)
        title = str(_get(raw, "title") or "").strip()
        final = _parse_dt(_get(raw, "deadline"))
        entry = _parse_dt(_get(raw, "newEntrantDeadline", "mergerDeadline")) or final
        start = _parse_dt(_get(raw, "enabledDate"))
        return {
            "external_id": ref or str(_get(raw, "id")),
            "source_url": url,
            "title": title,
            "description": (str(_get(raw, "description") or "")[:280] or None),
            "organizer_name": _get(raw, "organizationName") or "Kaggle",
            "official_url": url,
            "registration_url": url,
            "registration_start": start,
            "registration_deadline": entry,
            "event_start": start,
            "event_end": final,
            "timezone": "UTC",
            "prize_pool": amount,
            "prize_currency": currency,
            "prize_details": str(reward) if reward and not amount else None,
            "participation_mode": "online",
            "location": "Online",
            "team_min_size": 1,
            "team_max_size": _get(raw, "maxTeamSize"),
            "domains": sorted(set(map_domains(title, tag_text) + ["machine-learning", "data-science"])),
        }
