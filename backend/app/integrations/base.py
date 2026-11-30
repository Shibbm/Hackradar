"""Base class and pipeline shared by every source integration.

Pipeline per record: fetch (authorized method) -> normalize -> validate ->
duplicate check -> save/update -> log errors. The source's last_checked_at is
always recorded, even when the run fails.
"""
from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any, ClassVar

import httpx
from pydantic import Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AdminVerification, EventSource, IngestionLog, IngestionMethod, Source, VerificationKind,
)
from app.schemas import HackathonIn
from app.services import dedupe
from app.services.hackathons import create_hackathon, update_hackathon

log = logging.getLogger("hackradar.ingestion")

USER_AGENT = "HackRadarBot/1.0 (+https://github.com/hackradar; respects robots.txt and API terms)"


class NormalizedEvent(HackathonIn):
    external_id: str = Field(min_length=1, max_length=255)
    source_url: str = Field(min_length=8, max_length=500)


class IntegrationNotConfigured(Exception):
    pass


class BaseIntegration:
    key: ClassVar[str]
    name: ClassVar[str]
    website: ClassVar[str | None] = None
    method: ClassVar[IngestionMethod] = IngestionMethod.MANUAL_ONLY
    manual_reason: ClassVar[str | None] = None  # why automated collection is not implemented

    def __init__(self, source: Source, client: httpx.Client | None = None):
        self.source = source
        self._client = client

    # -- to implement -------------------------------------------------------
    def fetch(self, client: httpx.Client) -> Iterable[dict[str, Any]]:
        raise NotImplementedError

    def normalize(self, raw: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError

    def check_configured(self) -> None:
        """Raise IntegrationNotConfigured if credentials/config are missing."""

    # -- pipeline -----------------------------------------------------------
    @property
    def is_automated(self) -> bool:
        return self.method != IngestionMethod.MANUAL_ONLY

    def client(self) -> httpx.Client:
        return self._client or httpx.Client(timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True)

    def run(self, db: Session, triggered_by: str = "scheduler", now: datetime | None = None) -> IngestionLog:
        now = now or datetime.now(timezone.utc)
        entry = IngestionLog(source_id=self.source.id, started_at=now, triggered_by=triggered_by, errors=[])
        db.add(entry)
        self.source.last_checked_at = now

        if not self.is_automated:
            entry.status, entry.finished_at = "skipped", now
            entry.errors = [f"manual-only source: {self.manual_reason or 'no authorized automated method'}"]
            db.commit()
            return entry
        try:
            self.check_configured()
            client = self.client()
            try:
                raws = list(self.fetch(client))
            finally:
                if self._client is None:
                    client.close()
        except Exception as exc:  # noqa: BLE001
            log.exception("fetch failed for %s", self.key)
            entry.status, entry.error_count = "failed", 1
            entry.errors = [f"fetch: {type(exc).__name__}: {exc}"[:1000]]
            entry.finished_at = datetime.now(timezone.utc)
            self.source.last_error = entry.errors[0]
            db.commit()
            return entry

        entry.fetched_count = len(raws)
        errors: list[str] = []
        for raw in raws:
            try:
                with db.begin_nested():
                    result = self.upsert(db, raw, now)
                if result:
                    setattr(entry, f"{result}_count", getattr(entry, f"{result}_count") + 1)
            except ValidationError as exc:
                errors.append(f"validation ({self._ext(raw)}): {exc.errors()[0]['loc']} {exc.errors()[0]['msg']}")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"record ({self._ext(raw)}): {type(exc).__name__}: {exc}"[:500])

        entry.error_count = len(errors)
        entry.errors = errors[:100]
        entry.status = "success" if not errors else ("partial" if len(errors) < len(raws) else "failed")
        entry.finished_at = datetime.now(timezone.utc)
        if entry.status != "failed":
            self.source.last_success_at = entry.finished_at
            self.source.last_error = None
        else:
            self.source.last_error = errors[0] if errors else None
        db.commit()
        return entry

    @staticmethod
    def _ext(raw: dict) -> str:
        return str(raw.get("id") or raw.get("uid") or raw.get("ref") or "?")[:80]

    def upsert(self, db: Session, raw: dict, now: datetime) -> str | None:
        """Returns one of: created | updated | duplicate | flagged | None (unchanged)."""
        ev = NormalizedEvent.model_validate(self.normalize(raw))
        digest = hashlib.sha256(json.dumps(ev.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
        payload = HackathonIn.model_validate(ev.model_dump(exclude={"external_id", "source_url"}))

        link = db.scalar(select(EventSource).where(EventSource.source_id == self.source.id,
                                                   EventSource.external_id == ev.external_id))
        if link:  # already known from this source
            link.last_seen_at = now
            h = link.hackathon
            h.last_synced_at = now
            if link.raw_hash == digest:
                return None
            link.raw_hash = digest
            fields = payload.model_dump(exclude_unset=True, exclude={"domains"})
            # Never overwrite admin-curated values with blanks from a source.
            fields = {k: v for k, v in fields.items() if v is not None}
            if payload.domains:
                fields["domains"] = payload.domains
            update_hackathon(db, h, fields, changed_by=f"ingestion:{self.key}", now=now)
            return "updated"

        match = dedupe.find_match(db, dedupe.Candidate(
            title=ev.title, organizer_name=ev.organizer_name,
            official_url=str(ev.official_url) if ev.official_url else None,
            registration_url=str(ev.registration_url) if ev.registration_url else None,
            event_start=ev.event_start, event_end=ev.event_end))

        if match.outcome == dedupe.DEFINITE:
            db.add(EventSource(hackathon_id=match.hackathon.id, source_id=self.source.id,
                               external_id=ev.external_id, source_url=ev.source_url, raw_hash=digest,
                               collected_at=now, last_seen_at=now))
            match.hackathon.last_synced_at = now
            return "duplicate"

        h = create_hackathon(db, payload, self.source, changed_by=f"ingestion:{self.key}", now=now)
        h.last_synced_at = now
        db.add(EventSource(hackathon_id=h.id, source_id=self.source.id, external_id=ev.external_id,
                           source_url=ev.source_url, raw_hash=digest, collected_at=now, last_seen_at=now))
        if match.outcome == dedupe.UNCERTAIN:
            db.add(AdminVerification(kind=VerificationKind.DUPLICATE, hackathon_id=h.id,
                                     candidate_hackathon_id=match.hackathon.id, score=match.score,
                                     reason=f"Possible duplicate: {match.reason}"))
            return "flagged"
        return "created"


class ManualOnlyIntegration(BaseIntegration):
    method = IngestionMethod.MANUAL_ONLY

    def fetch(self, client):  # pragma: no cover - never called for manual sources
        return []
