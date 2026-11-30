"""Authorized iCalendar feed integration.

Organizers, college clubs and communities commonly publish an .ics calendar
specifically so others can subscribe to it. An admin adds a feed only after
confirming the publisher permits it (recorded in the feed's `permission_note`).

Source config example:
{
  "feeds": [
    {"url": "https://example.edu/hackathons.ics", "organizer": "Example University ACM",
     "default_mode": "offline", "country": "India", "permission_note": "Public subscribe link on their site"}
  ]
}

Standard iCalendar has no registration fields. Publishers may add the optional
properties X-REGISTRATION-START, X-REGISTRATION-DEADLINE, X-REGISTRATION-URL,
X-PRIZE-POOL, X-PRIZE-CURRENCY, X-PARTICIPATION-MODE. Without them registration
status stays Unknown — it is never guessed from event dates.
"""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any

import httpx
from icalendar import Calendar
from icalendar.prop import vDDDTypes

from app.integrations.base import BaseIntegration, IntegrationNotConfigured
from app.integrations.domain_map import map_domains
from app.models import IngestionMethod

MAX_EXCERPT = 280


def _dt(value: Any, tz_name: str) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, vDDDTypes):
        value = value.dt
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            try:
                value = vDDDTypes.from_ical(value.strip())
            except Exception:  # noqa: BLE001
                return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            from zoneinfo import ZoneInfo
            value = value.replace(tzinfo=ZoneInfo(tz_name))
        return value.astimezone(timezone.utc)
    if isinstance(value, date):  # all-day: interpret in the event's timezone
        from zoneinfo import ZoneInfo
        return datetime.combine(value, time.min, tzinfo=ZoneInfo(tz_name)).astimezone(timezone.utc)
    return None


def _excerpt(text: str | None) -> str | None:
    if not text:
        return None
    t = " ".join(str(text).split())
    return t if len(t) <= MAX_EXCERPT else t[:MAX_EXCERPT].rsplit(" ", 1)[0] + "…"


class ICalFeedIntegration(BaseIntegration):
    key = "ical_feeds"
    name = "Authorized iCalendar feeds"
    method = IngestionMethod.AUTHORIZED_FEED

    def check_configured(self) -> None:
        if not (self.source.config or {}).get("feeds"):
            raise IntegrationNotConfigured("No feeds configured. Add {'feeds': [{'url': ...}]} in source config.")

    def fetch(self, client: httpx.Client):
        for feed in self.source.config["feeds"]:
            resp = client.get(feed["url"])
            resp.raise_for_status()
            cal = Calendar.from_ical(resp.content)
            cal_tz = str(cal.get("X-WR-TIMEZONE") or feed.get("timezone") or "UTC")
            for comp in cal.walk("VEVENT"):
                yield {"_feed": feed, "_tz": cal_tz, "component": comp, "id": str(comp.get("UID", "?"))}

    def normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        c, feed, tz_name = raw["component"], raw["_feed"], raw["_tz"]
        uid = str(c.get("UID") or "").strip()
        if not uid:
            raise ValueError("VEVENT without UID")
        tzid = None
        dtstart = c.get("DTSTART")
        if dtstart is not None and getattr(dtstart.dt, "tzinfo", None) is not None:
            tzid = str(getattr(dtstart.dt.tzinfo, "key", None) or "") or None
        tz_name = tzid or tz_name

        url = str(c.get("URL")) if c.get("URL") else None
        reg_url = str(c.get("X-REGISTRATION-URL")) if c.get("X-REGISTRATION-URL") else url
        categories = []
        cats = c.get("CATEGORIES")
        for cat in (cats if isinstance(cats, list) else [cats] if cats else []):
            categories += [str(x) for x in cat.cats]
        summary = str(c.get("SUMMARY") or "").strip()
        location = str(c.get("LOCATION")).strip() if c.get("LOCATION") else None
        mode = str(c.get("X-PARTICIPATION-MODE") or "").lower() or feed.get("default_mode") or "unknown"
        if mode == "unknown" and location and location.lower() in ("online", "virtual", "remote"):
            mode = "online"
        prize = c.get("X-PRIZE-POOL")

        return {
            "external_id": uid[:255],
            "source_url": url or feed["url"],
            "title": summary,
            "description": _excerpt(c.get("DESCRIPTION")),
            "organizer_name": feed.get("organizer") or (str(c.get("ORGANIZER").params.get("CN"))
                                                       if c.get("ORGANIZER") is not None and
                                                       c.get("ORGANIZER").params.get("CN") else None),
            "official_url": url,
            "registration_url": reg_url,
            "event_start": _dt(dtstart, tz_name),
            "event_end": _dt(c.get("DTEND"), tz_name),
            "registration_start": _dt(c.get("X-REGISTRATION-START"), tz_name),
            "registration_deadline": _dt(c.get("X-REGISTRATION-DEADLINE"), tz_name),
            "timezone": tz_name,
            "location": location,
            "country": feed.get("country"),
            "participation_mode": mode if mode in ("online", "offline", "hybrid") else "unknown",
            "prize_pool": str(prize) if prize else None,
            "prize_currency": str(c.get("X-PRIZE-CURRENCY") or "USD") if prize else None,
            "domains": map_domains(summary, " ".join(categories)),
        }
