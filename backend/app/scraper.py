"""Live hackathon scraper for Devfolio, Unstop and Devpost.

How it works
------------
1. Each site has its own `scrape_<site>()` function. It returns a list of plain
   dicts with the same keys for every site (title, organizer, description,
   start_date, end_date, registration_deadline, location, prize_pool, themes,
   registration_url, source, image_url, ...).
2. `save_hackathons()` writes those dicts into the EXISTING `Hackathon` model
   (via the existing create_hackathon / update_hackathon services, so slugs,
   organizers, domains and registration/event status are all handled the same
   way as before). Matching is by title + source: existing -> update, new -> insert.
3. `run_scrape()` runs all three sites. Each site is wrapped in try/except, so if
   one site fails or blocks us, the other two still save their data, and the
   failed site's previously saved rows are left untouched in the DB.
   GET /api/hackathons always reads from the DB, so it keeps returning the last
   saved real data even when every site is down.

Why JSON endpoints and not only HTML?
-------------------------------------
All three listing pages are rendered by JavaScript in the browser. A plain
`requests.get("https://unstop.com/hackathons")` returns an almost empty HTML
shell with no hackathons in it. So each scraper reads the same JSON data the
page itself loads (Devfolio's embedded __NEXT_DATA__ / search API, Unstop's
public search API, Devpost's listing API). BeautifulSoup is used to pull the
embedded JSON out of the HTML and to turn HTML snippets (descriptions, prize
text) into clean plain text.

These sites can change their page/API structure at any time. Every field is
read defensively (missing field -> None) so a change breaks only that field,
not the whole scraper. Check the logs if a source suddenly returns 0 items.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import requests
from bs4 import BeautifulSoup
from pydantic import ValidationError
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.integrations.domain_map import map_domains
from app.models import EventSource, Hackathon, IngestionLog, Organizer, Source
from app.schemas import HackathonIn
from app.services.hackathons import create_hackathon, update_hackathon
from app.services.normalize import normalize_title

log = logging.getLogger("hackradar.scraper")

# A normal browser User-Agent. Some sites return 403 to unknown bot agents.
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
TIMEOUT = 20          # seconds per HTTP request
PAGE_DELAY = 1.0      # seconds to wait between page requests (be polite)
MAX_PAGES = 5         # max listing pages fetched per site per run

# Only one scrape may run at a time (startup job, 6-hour job and manual refresh).
_scrape_lock = threading.Lock()


# =============================================================== small helpers
def _clean_html(html: str | None, max_len: int = 1000) -> str | None:
    """Turn an HTML snippet into short plain text (used for descriptions/prizes)."""
    if not html:
        return None
    text = BeautifulSoup(str(html), "lxml").get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return None
    return text if len(text) <= max_len else text[: max_len - 1].rsplit(" ", 1)[0] + "…"


def _parse_iso(value: Any) -> datetime | None:
    """Parse an ISO-8601 date like '2026-12-28T15:01:00+05:30' into a UTC datetime.

    Converting to UTC matters: the DB stores UTC, so comparing a +05:30 value with
    the stored UTC value would otherwise look like a "change" on every scrape.
    """
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def _parse_money(text: Any) -> tuple[Decimal | None, str | None]:
    """'$147,105' -> (147105, 'USD'); '₹ 50,000' -> (50000, 'INR'); 'Swag' -> (None, None)."""
    if text in (None, ""):
        return None, None
    s = str(text)
    symbols = {"$": "USD", "₹": "INR", "€": "EUR", "£": "GBP"}
    cur = next((c for sym, c in symbols.items() if sym in s), None)
    m = re.search(r"\b(USD|INR|EUR|GBP)\b", s, re.I)
    if m:
        cur = m.group(1).upper()
    num = re.search(r"\d[\d,]*(?:\.\d+)?", s)
    if not num:
        return None, None
    try:
        return Decimal(num.group(0).replace(",", "")), cur or "USD"
    except InvalidOperation:
        return None, None


def _get(url: str, **kwargs) -> requests.Response:
    """GET with our headers and timeout. Raises on HTTP errors (403, 429, 500...)."""
    r = requests.get(url, headers=HEADERS, timeout=TIMEOUT, **kwargs)
    r.raise_for_status()
    return r


def _empty_item(source: str) -> dict:
    """The common shape every scraper returns (one dict per hackathon)."""
    return {
        "external_id": None, "title": None, "organizer": None, "description": None,
        "start_date": None, "end_date": None, "registration_start": None, "registration_deadline": None,
        "mode": "unknown",  # online | offline | hybrid | unknown
        "location": None, "city": None, "country": None,
        "prize_pool": None, "prize_currency": None, "prize_text": None,
        "themes": [], "registration_url": None, "image_url": None,
        "team_min": None, "team_max": None, "source": source,
    }


# ==================================================================== DEVFOLIO
DEVFOLIO_PAGES = ["https://devfolio.co/hackathons/open", "https://devfolio.co/hackathons/upcoming"]
DEVFOLIO_API = "https://api.devfolio.co/api/search/hackathons"


def _find_devfolio_events(node: Any, out: list[dict]) -> None:
    """Walk any JSON tree and collect dicts that look like Devfolio hackathons."""
    if isinstance(node, dict):
        if node.get("slug") and node.get("name") and ("starts_at" in node or "ends_at" in node):
            out.append(node)
            return
        for v in node.values():
            _find_devfolio_events(v, out)
    elif isinstance(node, list):
        for v in node:
            _find_devfolio_events(v, out)


def _devfolio_raw_events() -> list[dict]:
    """Get raw hackathon dicts from Devfolio.

    Step 1: download the listing page and read the JSON embedded in the
            <script id="__NEXT_DATA__"> tag with BeautifulSoup.
    Step 2: if that finds nothing, call the search API the page itself uses.
    """
    found: list[dict] = []
    for url in DEVFOLIO_PAGES:
        try:
            soup = BeautifulSoup(_get(url).text, "lxml")
            tag = soup.find("script", id="__NEXT_DATA__")
            if tag and tag.string:
                _find_devfolio_events(json.loads(tag.string), found)
        except Exception as exc:  # noqa: BLE001 - try the API next
            log.warning("devfolio page %s failed: %s", url, exc)
        time.sleep(PAGE_DELAY)

    if not found:
        for kind in ("application_open", "upcoming"):
            r = requests.post(DEVFOLIO_API, json={"type": kind, "from": 0, "size": 50},
                              headers={**HEADERS, "Content-Type": "application/json"}, timeout=TIMEOUT)
            r.raise_for_status()
            data = r.json()
            hits = (data.get("hits") or {}).get("hits") or data.get("hits") or []
            for h in hits if isinstance(hits, list) else []:
                found.append(h.get("_source", h))
            time.sleep(PAGE_DELAY)

    # Remove duplicates (same slug seen on both the "open" and "upcoming" lists).
    unique = {ev["slug"]: ev for ev in found if ev.get("slug")}
    return list(unique.values())


def scrape_devfolio() -> list[dict]:
    """Scrape open + upcoming hackathons from Devfolio."""
    items = []
    for ev in _devfolio_raw_events():
        it = _empty_item("devfolio")
        settings = ev.get("hackathon_setting") or ev.get("settings") or {}
        it["external_id"] = str(ev.get("uuid") or ev["slug"])
        it["title"] = (ev.get("name") or "").strip()
        org = ev.get("organization") or ev.get("organisation") or {}
        it["organizer"] = org.get("name") if isinstance(org, dict) else None
        it["description"] = _clean_html(ev.get("tagline") or ev.get("desc"), 500)
        it["start_date"] = _parse_iso(ev.get("starts_at"))
        it["end_date"] = _parse_iso(ev.get("ends_at"))
        it["registration_start"] = _parse_iso(settings.get("reg_starts_at"))
        it["registration_deadline"] = _parse_iso(settings.get("reg_ends_at"))
        is_online = ev.get("is_online")
        it["mode"] = "online" if is_online is True else "offline" if is_online is False else "unknown"
        it["city"] = ev.get("city") or None
        it["country"] = ev.get("country") or None
        it["location"] = "Online" if is_online else ", ".join(
            p for p in (ev.get("location") or it["city"], it["country"]) if p) or None
        themes = []
        for t in ev.get("themes") or []:
            name = (t.get("theme") or {}).get("name") if isinstance(t, dict) else t
            if isinstance(t, dict) and not name:
                name = t.get("name")
            if name:
                themes.append(str(name))
        it["themes"] = themes
        prize = ev.get("prize_amount") or ev.get("total_prize") or ev.get("prizes_total")
        it["prize_pool"], it["prize_currency"] = _parse_money(prize)
        it["prize_text"] = str(prize) if prize else None
        it["registration_url"] = f"https://{ev['slug']}.devfolio.co/"
        img = ev.get("cover_img") or ev.get("logo")
        it["image_url"] = img if isinstance(img, str) and img.startswith("http") else None
        it["team_min"] = settings.get("team_min")
        it["team_max"] = settings.get("team_size") or settings.get("team_max")
        if it["title"]:
            items.append(it)
    return items


# ====================================================================== UNSTOP
UNSTOP_API = "https://unstop.com/api/public/opportunity/search-result"


def scrape_unstop() -> list[dict]:
    """Scrape hackathons with open registration from Unstop's public search API."""
    items = []
    for page in range(1, MAX_PAGES + 1):
        r = _get(UNSTOP_API, params={"opportunity": "hackathons", "page": page,
                                     "per_page": 30, "oppstatus": "open"})
        block = r.json().get("data") or {}
        rows = block.get("data") or []
        for ev in rows:
            it = _empty_item("unstop")
            reg = ev.get("regnRequirements") or {}
            addr = ev.get("address_with_country_logo") or {}
            org = ev.get("organisation") or {}
            it["external_id"] = str(ev.get("id"))
            it["title"] = (ev.get("title") or "").strip()
            it["organizer"] = org.get("name")
            it["description"] = _clean_html(ev.get("details"), 500)
            it["start_date"] = _parse_iso(ev.get("start_date"))
            it["end_date"] = _parse_iso(ev.get("end_date"))
            it["registration_start"] = _parse_iso(reg.get("start_regn_dt"))
            it["registration_deadline"] = _parse_iso(reg.get("end_regn_dt"))
            region = (ev.get("region") or "").lower()
            it["mode"] = region if region in ("online", "offline", "hybrid") else "unknown"
            country = addr.get("country")
            it["city"] = (addr.get("city") or None)
            it["country"] = (country.get("name") if isinstance(country, dict) else country) or None
            it["location"] = "Online" if it["mode"] == "online" else ", ".join(
                p for p in (it["city"], addr.get("state") or None, it["country"]) if p) or None
            # Prize pool = sum of cash prizes listed on the opportunity.
            total, currency = Decimal(0), None
            for p in ev.get("prizes") or []:
                amount, cur = _parse_money(p.get("cash"))
                if amount:
                    total += amount
                    currency = (p.get("currency") or "").upper() or currency or cur
            if total > 0:
                it["prize_pool"] = total
                it["prize_currency"] = {"FA-RUPEE": "INR", "₹": "INR", "FA-DOLLAR": "USD", "$": "USD"}.get(
                    currency or "", currency if currency and len(currency) == 3 else "INR")
            themes = [s.get("skill") or s.get("name") for s in ev.get("required_skills") or [] if isinstance(s, dict)]
            wf = ev.get("workfunction") or {}
            if isinstance(wf, dict) and wf.get("name"):
                themes.append(wf["name"])
            it["themes"] = [t for t in themes if t]
            it["registration_url"] = ev.get("seo_url") or (
                f"https://unstop.com/{ev['public_url']}" if ev.get("public_url") else None)
            img = ev.get("banner_mobile") or ev.get("logoUrl2") or org.get("logoUrl2")
            it["image_url"] = img.get("image_url") if isinstance(img, dict) else img
            it["team_min"] = reg.get("min_team_size")
            it["team_max"] = reg.get("max_team_size")
            if it["title"]:
                items.append(it)
        if not block.get("next_page_url") or not rows:
            break
        time.sleep(PAGE_DELAY)
    return items


# ===================================================================== DEVPOST
DEVPOST_API = "https://devpost.com/api/hackathons"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def _devpost_dates(text: str | None) -> tuple[datetime | None, datetime | None]:
    """Parse Devpost's date range text.

    Handles: 'Dec 19, 2026 - Jan 18, 2027', 'Nov 01 - 30, 2026', 'Dec 01 - Jan 15, 2027'.
    """
    if not text or " - " not in text:
        return None, None
    left, right = [s.strip() for s in text.split(" - ", 1)]
    year_m = re.search(r"(\d{4})$", right)
    if not year_m:
        return None, None
    end_year = int(year_m.group(1))

    def parse(part: str, default_month: str | None, default_year: int):
        m = re.match(r"(?:([A-Za-z]{3})\w*\s+)?(\d{1,2})(?:,\s*(\d{4}))?", part)
        if not m:
            return None, None
        mon = (m.group(1) or default_month or "").title()
        if mon not in MONTHS:
            return None, None
        year = int(m.group(3)) if m.group(3) else default_year
        return datetime(year, MONTHS.index(mon) + 1, int(m.group(2)), tzinfo=timezone.utc), mon

    left_mon = re.match(r"([A-Za-z]{3})", left)
    # 'Nov 01 - 30, 2026': the right side has no month, so it reuses the left side's month.
    end, end_mon = parse(right, left_mon.group(1) if left_mon else None, end_year)
    start, _ = parse(left, left_mon.group(1) if left_mon else end_mon, end_year)
    if start and end and start > end:  # e.g. 'Dec 20 - Jan 10, 2027' -> start is previous year
        start = start.replace(year=start.year - 1)
    if end:
        end = end.replace(hour=23, minute=59)
    return start, end


def scrape_devpost() -> list[dict]:
    """Scrape open + upcoming hackathons from Devpost's listing API."""
    items = []
    for page in range(1, MAX_PAGES + 1):
        r = _get(DEVPOST_API, params=[("status[]", "upcoming"), ("status[]", "open"), ("page", page)])
        rows = r.json().get("hackathons") or []
        for ev in rows:
            it = _empty_item("devpost")
            it["external_id"] = str(ev.get("id"))
            it["title"] = (ev.get("title") or "").strip()
            it["organizer"] = ev.get("organization_name")
            it["start_date"], it["end_date"] = _devpost_dates(ev.get("submission_period_dates"))
            it["registration_deadline"] = it["end_date"]  # Devpost: you can join until submissions close
            loc = ev.get("displayed_location") or {}
            loc_text = (loc.get("location") or "").strip()
            if loc.get("icon") == "globe" or loc_text.lower() == "online":
                it["mode"], it["location"] = "online", "Online"
            elif loc_text:
                it["mode"], it["location"] = "offline", loc_text
                parts = [p.strip() for p in loc_text.split(",")]
                it["city"] = parts[0] or None
                it["country"] = parts[-1] if len(parts) > 1 else None
            prize_text = _clean_html(ev.get("prize_amount"), 100)
            it["prize_text"] = prize_text
            it["prize_pool"], it["prize_currency"] = _parse_money(prize_text)
            it["themes"] = [t.get("name") for t in ev.get("themes") or [] if t.get("name")]
            it["description"] = ("Themes: " + ", ".join(it["themes"])) if it["themes"] else None
            it["registration_url"] = ev.get("url")
            thumb = ev.get("thumbnail_url") or ""
            it["image_url"] = ("https:" + thumb) if thumb.startswith("//") else (thumb or None)
            if it["title"]:
                items.append(it)
        if len(rows) == 0:
            break
        time.sleep(PAGE_DELAY)
    return items


SCRAPERS = {"devfolio": scrape_devfolio, "unstop": scrape_unstop, "devpost": scrape_devpost}


# ================================================================= DB saving
def _to_hackathon_in(it: dict) -> HackathonIn:
    """Convert one scraped dict into the existing HackathonIn schema (validates fields)."""
    url = it["registration_url"]
    prize = it["prize_pool"] if it["prize_pool"] and it["prize_pool"] > 0 else None
    tmin, tmax = it.get("team_min"), it.get("team_max")
    tmin = int(tmin) if isinstance(tmin, (int, float)) and 1 <= tmin <= 100 else None
    tmax = int(tmax) if isinstance(tmax, (int, float)) and 1 <= tmax <= 100 else None
    if tmin and tmax and tmax < tmin:
        tmin = tmax = None
    return HackathonIn(
        title=it["title"][:255],
        description=it["description"],
        organizer_name=(it["organizer"] or None) and str(it["organizer"])[:200],
        official_url=url,
        registration_url=url,
        banner_url=it["image_url"] if it["image_url"] and str(it["image_url"]).startswith("http") else None,
        registration_start=it["registration_start"],
        registration_deadline=it["registration_deadline"],
        event_start=it["start_date"],
        event_end=it["end_date"],
        prize_pool=prize,
        prize_currency=it["prize_currency"] if prize else None,
        prize_details=it["prize_text"],
        location=(it["location"] or None) and it["location"][:255],
        city=(it["city"] or None) and str(it["city"])[:120],
        country=(it["country"] or None) and str(it["country"])[:80],
        participation_mode=it["mode"],
        team_min_size=tmin,
        team_max_size=tmax,
        domains=map_domains(it["title"], *it["themes"]),
    )


def _find_existing(db: Session, source: Source, it: dict) -> Hackathon | None:
    """De-duplication: same title + same source = same hackathon.

    Falls back to the source's own ID (external_id) so a renamed event is still
    recognised instead of being inserted twice.
    """
    h = db.scalar(select(Hackathon).where(Hackathon.source_id == source.id,
                                          Hackathon.normalized_title == normalize_title(it["title"])))
    if h is None and it["external_id"]:
        link = db.scalar(select(EventSource).where(EventSource.source_id == source.id,
                                                   EventSource.external_id == it["external_id"]))
        h = link.hackathon if link else None
    return h


def save_hackathons(db: Session, source_key: str, items: list[dict]) -> dict:
    """Insert new hackathons and update existing ones. Returns counts for this source."""
    source = db.scalar(select(Source).where(Source.key == source_key))
    now = datetime.now(timezone.utc)
    added = updated = unchanged = skipped = 0
    errors: list[str] = []
    for it in items:
        try:
            with db.begin_nested():  # one bad record never breaks the others
                payload = _to_hackathon_in(it)
                existing = _find_existing(db, source, it)
                if existing:
                    fields = payload.model_dump(exclude_none=True, exclude={"domains"})
                    if payload.domains:
                        fields["domains"] = payload.domains
                    changed = update_hackathon(db, existing, fields, changed_by=f"scraper:{source_key}", now=now)
                    existing.last_synced_at = now
                    updated, unchanged = (updated + 1, unchanged) if changed else (updated, unchanged + 1)
                    h = existing
                else:
                    h = create_hackathon(db, payload, source, changed_by=f"scraper:{source_key}", now=now)
                    h.last_synced_at = now
                    added += 1
                # Keep one EventSource row per listing (used by the detail page "sources" list).
                ext = it["external_id"] or normalize_title(it["title"])[:255]
                link = db.scalar(select(EventSource).where(EventSource.source_id == source.id,
                                                           EventSource.external_id == ext))
                if link is None:
                    db.add(EventSource(hackathon_id=h.id, source_id=source.id, external_id=ext,
                                       source_url=it["registration_url"] or source.website or "https://unknown",
                                       collected_at=now, last_seen_at=now))
                else:
                    link.last_seen_at = now
        except ValidationError as exc:
            skipped += 1
            e = exc.errors()[0]
            errors.append(f"{it.get('title')!r}: {e['loc']} {e['msg']}")
        except Exception as exc:  # noqa: BLE001
            skipped += 1
            errors.append(f"{it.get('title')!r}: {type(exc).__name__}: {exc}"[:300])
    db.commit()
    return {"added": added, "updated": updated, "unchanged": unchanged, "skipped": skipped, "errors": errors[:20]}


def purge_demo_data(db: Session) -> int:
    """Delete the old sample/demo hackathons (and their demo organizers). Returns rows deleted."""
    ids = db.scalars(select(Hackathon.id).outerjoin(Organizer, Hackathon.organizer_id == Organizer.id).where(or_(
        Hackathon.is_demo.is_(True),
        Hackathon.title.like("[DEMO]%"),
        Organizer.name.like("Demo Org:%"),
    ))).all()
    if ids:
        db.execute(delete(EventSource).where(EventSource.hackathon_id.in_(ids)))
        db.execute(delete(Hackathon).where(Hackathon.id.in_(ids)))
    used = select(Hackathon.organizer_id).where(Hackathon.organizer_id.is_not(None))
    db.execute(delete(Organizer).where(Organizer.name.like("Demo Org:%"), Organizer.id.not_in(used)))
    db.commit()
    if ids:
        log.info("purged %s demo hackathons", len(ids))
    return len(ids)


# ================================================================ main entry
def run_scrape(triggered_by: str = "scheduler") -> dict:
    """Scrape all sites and save to the DB. Never raises; always returns a summary.

    If a site fails, its error is reported and its old rows stay in the DB
    (that is the fallback: the API keeps serving the last saved real data).
    """
    if not _scrape_lock.acquire(blocking=False):
        return {"status": "busy", "message": "A scrape is already running. Try again in a minute."}
    started = datetime.now(timezone.utc)
    summary: dict[str, Any] = {"status": "ok", "added": 0, "updated": 0, "unchanged": 0,
                               "started_at": started.isoformat(), "sources": {}}
    try:
        with SessionLocal() as db:
            purge_demo_data(db)
            for key, scrape in SCRAPERS.items():
                source = db.scalar(select(Source).where(Source.key == key))
                entry = IngestionLog(source_id=source.id, started_at=datetime.now(timezone.utc),
                                     triggered_by=triggered_by, errors=[])
                source.last_checked_at = entry.started_at
                result: dict[str, Any] = {"ok": False, "found": 0, "added": 0, "updated": 0,
                                          "unchanged": 0, "skipped": 0, "error": None}
                try:
                    items = scrape()
                    result["found"] = len(items)
                    if not items:
                        raise RuntimeError("0 hackathons found (site layout/API may have changed or blocked us)")
                    saved = save_hackathons(db, key, items)
                    result.update({k: saved[k] for k in ("added", "updated", "unchanged", "skipped")}, ok=True)
                    entry.status = "success" if not saved["errors"] else "partial"
                    entry.errors = saved["errors"]
                    source.is_enabled, source.last_success_at, source.last_error = True, datetime.now(timezone.utc), None
                    source.notes = "Collected automatically by app/scraper.py"
                except Exception as exc:  # noqa: BLE001 - one site failing must not stop the others
                    db.rollback()
                    source = db.scalar(select(Source).where(Source.key == key))
                    msg = f"{type(exc).__name__}: {exc}"[:500]
                    log.warning("scrape %s failed: %s (keeping last saved data)", key, msg)
                    result["error"] = msg
                    entry = IngestionLog(source_id=source.id, started_at=started, triggered_by=triggered_by,
                                         status="failed", error_count=1, errors=[msg])
                    source.last_checked_at, source.last_error = datetime.now(timezone.utc), msg
                entry.fetched_count, entry.created_count = result["found"], result["added"]
                entry.updated_count, entry.error_count = result["updated"], max(entry.error_count or 0,
                                                                                result["skipped"])
                entry.finished_at = datetime.now(timezone.utc)
                db.add(entry)
                db.commit()
                summary["sources"][key] = result
                for k in ("added", "updated", "unchanged"):
                    summary[k] += result[k]

            failed = [k for k, v in summary["sources"].items() if not v["ok"]]
            if failed:
                summary["status"] = "partial" if len(failed) < len(SCRAPERS) else "failed_using_cached_data"
            summary["total_in_db"] = db.query(Hackathon).filter(Hackathon.is_archived.is_(False)).count()
    except Exception as exc:  # noqa: BLE001 - DB down etc.; API still serves what it can
        log.exception("scrape run crashed")
        summary.update(status="error", message=f"{type(exc).__name__}: {exc}"[:500])
    finally:
        _scrape_lock.release()
    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    log.info("scrape done: %s", {k: v for k, v in summary.items() if k != "sources"})
    return summary


if __name__ == "__main__":  # python -m app.scraper  -> run one scrape from the terminal
    logging.basicConfig(level=logging.INFO)
    print(json.dumps(run_scrape(triggered_by="cli"), indent=2, default=str))
