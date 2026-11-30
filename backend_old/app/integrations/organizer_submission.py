"""Organizer-submitted events.

Organizers submit through the API; nothing is published until an admin
approves it. Approval runs the same duplicate check as automated ingestion.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.integrations.base import ManualOnlyIntegration
from app.models import (
    AdminVerification, EventSource, OrganizerSubmission, Source, SubmissionStatus, User, VerificationKind,
    VerificationStatus,
)
from app.schemas import HackathonIn
from app.services import dedupe
from app.services.hackathons import create_hackathon


class OrganizerSubmissionIntegration(ManualOnlyIntegration):
    key = "organizer_submission"
    name = "Organizer submissions"
    manual_reason = "Events arrive through the submission form and are approved by an admin."


def approve(db: Session, sub: OrganizerSubmission, source: Source, admin: User, notes: str | None = None):
    data = HackathonIn.model_validate(sub.payload)
    match = dedupe.find_match(db, dedupe.Candidate(
        title=data.title, organizer_name=data.organizer_name,
        official_url=str(data.official_url) if data.official_url else None,
        registration_url=str(data.registration_url) if data.registration_url else None,
        event_start=data.event_start))
    now = datetime.now(timezone.utc)
    if match.outcome == dedupe.DEFINITE:
        h = match.hackathon
    else:
        h = create_hackathon(db, data, source, changed_by=f"admin:{admin.id}",
                             verification_status=VerificationStatus.VERIFIED)
        h.last_verified_at = now
        if match.outcome == dedupe.UNCERTAIN:
            db.add(AdminVerification(kind=VerificationKind.DUPLICATE, hackathon_id=h.id,
                                     candidate_hackathon_id=match.hackathon.id, score=match.score,
                                     reason=f"Possible duplicate: {match.reason}"))
    db.add(EventSource(hackathon_id=h.id, source_id=source.id, external_id=f"submission-{sub.id}",
                       source_url=str(data.official_url or data.registration_url or "https://hackradar.local"),
                       collected_at=now, last_seen_at=now))
    sub.status, sub.reviewed_by, sub.reviewed_at = SubmissionStatus.APPROVED, admin.id, now
    sub.review_notes, sub.hackathon_id = notes, h.id
    return h
