"""Normalization helpers for titles, URLs, names, slugs and dates."""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

TRACKING_PARAMS = {"ref", "source", "fbclid", "gclid", "mc_cid", "mc_eid", "igshid", "si"}
TITLE_NOISE = {"the", "a", "an", "edition", "presents"}


def _ascii(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def normalize_title(title: str) -> str:
    t = _ascii(title).lower()
    t = t.replace("&", " and ")
    t = re.sub(r"[^a-z0-9]+", " ", t)
    t = re.sub(r"\b(\d+)(st|nd|rd|th)\b", r"\1", t)
    t = t.replace("hack a thon", "hackathon")
    words = [w for w in t.split() if w not in TITLE_NOISE]
    return " ".join(words)[:255]


def normalize_name(name: str) -> str:
    n = normalize_title(name)
    n = re.sub(r"\b(inc|llc|ltd|pvt|private|limited|org|foundation)\b", " ", n)
    return re.sub(r"\s+", " ", n).strip()[:200] or name.strip().lower()[:200]


def normalize_url(url: str | None) -> str | None:
    if not url:
        return None
    url = str(url).strip()
    if "://" not in url:
        url = "https://" + url
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    if parts.port and parts.port not in (80, 443):
        host = f"{host}:{parts.port}"
    path = re.sub(r"/+", "/", parts.path or "/")
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False)
             if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS]
    query.sort()
    return urlunsplit(("https", host, path, urlencode(query), ""))[:500]


def slugify(text: str, max_len: int = 240) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", _ascii(text).lower()).strip("-")
    return (s or "event")[:max_len].rstrip("-")


def ensure_aware(dt: datetime | None, tz_name: str = "UTC") -> datetime | None:
    """Interpret naive datetimes in the event's own timezone."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ZoneInfo(tz_name))
    return dt


# Rough, static conversion used only for sorting by prize across currencies.
# Displayed amounts are always the original value and currency.
USD_RATES = {"USD": 1.0, "EUR": 1.08, "GBP": 1.27, "INR": 0.012, "CAD": 0.73, "AUD": 0.66, "SGD": 0.74,
             "JPY": 0.0067, "CHF": 1.13, "AED": 0.27, "USDT": 1.0, "USDC": 1.0}


def to_usd(amount, currency: str | None):
    if amount is None:
        return None
    rate = USD_RATES.get((currency or "USD").upper())
    return None if rate is None else round(float(amount) * rate, 2)
