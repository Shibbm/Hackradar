"""Pydantic request/response schemas."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl, field_validator, model_validator

from app.models import (
    ApplicationStatus, EventStatus, IngestionMethod, ParticipationMode, RegistrationStatus,
    SubmissionStatus, VerificationStatus,
)

T = TypeVar("T")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


# -------------------------------------------------------------------- auth
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)

    @field_validator("password")
    @classmethod
    def strong(cls, v: str) -> str:
        if not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
            raise ValueError("Password must contain letters and numbers")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserOut(ORM):
    id: int
    email: EmailStr
    full_name: str
    bio: str | None = None
    avatar_url: str | None = None
    role_name: str
    is_active: bool
    created_at: datetime


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=120)
    bio: str | None = Field(None, max_length=2000)
    avatar_url: HttpUrl | None = None


class PreferencesIO(ORM):
    skills: list[str] = Field(default_factory=list, max_length=50)
    preferred_domains: list[str] = Field(default_factory=list, max_length=20)
    preferred_locations: list[str] = Field(default_factory=list, max_length=20)
    preferred_modes: list[ParticipationMode] = Field(default_factory=list)
    notify_new_in_domains: bool = True
    notify_deadlines: bool = True
    notify_saved_updates: bool = True
    email_notifications: bool = False


# -------------------------------------------------------------- reference
class DomainOut(ORM):
    id: int
    name: str
    slug: str


class OrganizerOut(ORM):
    id: int
    name: str
    website: str | None = None
    description: str | None = None


class SourceOut(ORM):
    id: int
    key: str
    name: str
    website: str | None
    ingestion_method: IngestionMethod
    is_enabled: bool
    notes: str | None
    config: dict
    last_checked_at: datetime | None
    last_success_at: datetime | None
    last_error: str | None


class SourceUpdate(BaseModel):
    is_enabled: bool | None = None
    config: dict | None = None
    notes: str | None = None


class SourceBrief(ORM):
    id: int
    key: str
    name: str
    website: str | None
    ingestion_method: IngestionMethod


class SourceLinkOut(ORM):
    source: SourceBrief
    source_url: str
    collected_at: datetime
    last_seen_at: datetime


# -------------------------------------------------------------- hackathons
class HackathonIn(BaseModel):
    """Used for admin creation, organizer submissions and normalized ingestion records."""
    title: str = Field(min_length=3, max_length=255)
    description: str | None = Field(None, max_length=5000)
    organizer_name: str | None = Field(None, max_length=200)
    organizer_website: HttpUrl | None = None
    official_url: HttpUrl | None = None
    registration_url: HttpUrl | None = None
    banner_url: HttpUrl | None = None
    registration_start: datetime | None = None
    registration_deadline: datetime | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None
    timezone: str = "UTC"
    prize_pool: Decimal | None = Field(None, ge=0)
    prize_currency: str | None = Field(None, min_length=3, max_length=3)
    prize_details: str | None = Field(None, max_length=5000)
    location: str | None = Field(None, max_length=255)
    city: str | None = Field(None, max_length=120)
    country: str | None = Field(None, max_length=80)
    participation_mode: ParticipationMode = ParticipationMode.UNKNOWN
    team_min_size: int | None = Field(None, ge=1, le=100)
    team_max_size: int | None = Field(None, ge=1, le=100)
    eligibility: str | None = Field(None, max_length=5000)
    problem_statements: list[str] | None = None
    schedule: list[dict] | None = None
    domains: list[str] = Field(default_factory=list, description="domain slugs")

    @field_validator("timezone")
    @classmethod
    def valid_tz(cls, v: str) -> str:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError(f"Unknown timezone: {v}")
        return v

    @field_validator("prize_currency")
    @classmethod
    def upper(cls, v):
        return v.upper() if v else v

    @model_validator(mode="after")
    def check_ranges(self):
        if self.team_min_size and self.team_max_size and self.team_max_size < self.team_min_size:
            raise ValueError("team_max_size must be >= team_min_size")
        # Naive datetimes are wall-clock times in the event's own timezone.
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(self.timezone)
        for f in ("registration_start", "registration_deadline", "event_start", "event_end"):
            v = getattr(self, f)
            if v is not None and v.tzinfo is None:
                object.__setattr__(self, f, v.replace(tzinfo=tz))
        return self


class HackathonUpdate(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=255)
    description: str | None = None
    organizer_name: str | None = None
    official_url: HttpUrl | None = None
    registration_url: HttpUrl | None = None
    banner_url: HttpUrl | None = None
    registration_start: datetime | None = None
    registration_deadline: datetime | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None
    timezone: str | None = None
    prize_pool: Decimal | None = Field(None, ge=0)
    prize_currency: str | None = None
    prize_details: str | None = None
    location: str | None = None
    city: str | None = None
    country: str | None = None
    participation_mode: ParticipationMode | None = None
    team_min_size: int | None = Field(None, ge=1)
    team_max_size: int | None = Field(None, ge=1)
    eligibility: str | None = None
    problem_statements: list[str] | None = None
    schedule: list[dict] | None = None
    domains: list[str] | None = None
    verification_status: VerificationStatus | None = None


class WinnerOut(ORM):
    id: int
    position: str
    team_name: str
    prize_amount: Decimal | None
    prize_currency: str | None
    source_url: str
    verified_at: datetime | None
    project: ProjectOut | None = None


class ProjectOut(ORM):
    id: int
    name: str
    summary: str | None
    github_url: str | None
    demo_url: str | None


class WinnerIn(BaseModel):
    position: str = Field(min_length=1, max_length=80)
    team_name: str = Field(min_length=1, max_length=200)
    prize_amount: Decimal | None = Field(None, ge=0)
    prize_currency: str | None = None
    source_url: HttpUrl
    project_name: str | None = None
    project_summary: str | None = None
    github_url: HttpUrl | None = None
    demo_url: HttpUrl | None = None


class HackathonCard(ORM):
    id: int
    title: str
    slug: str
    organizer: OrganizerOut | None
    source: SourceBrief
    banner_url: str | None
    registration_url: str | None
    official_url: str | None
    registration_start: datetime | None
    registration_deadline: datetime | None
    event_start: datetime | None
    event_end: datetime | None
    timezone: str
    prize_pool: Decimal | None
    prize_currency: str | None
    location: str | None
    city: str | None
    country: str | None
    participation_mode: ParticipationMode
    domains: list[DomainOut]
    registration_status: RegistrationStatus
    event_status: EventStatus
    verification_status: VerificationStatus
    is_demo: bool
    created_at: datetime


class HackathonDetail(HackathonCard):
    description: str | None
    prize_details: str | None
    team_min_size: int | None
    team_max_size: int | None
    eligibility: str | None
    problem_statements: list[str] | None
    schedule: list[dict] | None
    needs_verification: bool
    is_archived: bool
    last_verified_at: datetime | None
    last_synced_at: datetime | None
    updated_at: datetime
    event_sources: list[SourceLinkOut]
    verified_winners: list[WinnerOut] = Field(default_factory=list)


class StatsOut(BaseModel):
    total: int
    upcoming: int
    ongoing: int
    completed: int
    registration_open: int
    closing_soon: int
    countries: int
    organizers: int
    demo_only: bool


# ----------------------------------------------------- bookmarks / apps
class BookmarkOut(ORM):
    id: int
    created_at: datetime
    hackathon: HackathonCard


class ApplicationIn(BaseModel):
    hackathon_id: int
    status: ApplicationStatus = ApplicationStatus.INTERESTED
    team_name: str | None = Field(None, max_length=120)
    project_name: str | None = Field(None, max_length=200)
    project_url: HttpUrl | None = None
    notes: str | None = Field(None, max_length=5000)


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    team_name: str | None = Field(None, max_length=120)
    project_name: str | None = Field(None, max_length=200)
    project_url: HttpUrl | None = None
    notes: str | None = Field(None, max_length=5000)


class ApplicationOut(ORM):
    id: int
    status: ApplicationStatus
    team_name: str | None
    project_name: str | None
    project_url: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    hackathon: HackathonCard


class NotificationOut(ORM):
    id: int
    kind: str
    title: str
    body: str | None
    hackathon_id: int | None
    is_read: bool
    created_at: datetime


# ---------------------------------------------------------------- admin
class SubmissionOut(ORM):
    id: int
    submitted_by: int
    payload: dict
    status: SubmissionStatus
    review_notes: str | None
    reviewed_at: datetime | None
    hackathon_id: int | None
    created_at: datetime


class ReviewIn(BaseModel):
    notes: str | None = Field(None, max_length=2000)


class VerificationItemOut(ORM):
    id: int
    kind: str
    status: str
    score: float | None
    reason: str
    resolution: str | None
    created_at: datetime
    hackathon: HackathonCard
    candidate: HackathonCard | None


class ResolveIn(BaseModel):
    action: str = Field(pattern="^(merge|keep_separate|verify|reject|dismiss)$")


class IngestionLogOut(ORM):
    id: int
    source_id: int
    started_at: datetime
    finished_at: datetime | None
    status: str
    fetched_count: int
    created_count: int
    updated_count: int
    duplicate_count: int
    flagged_count: int
    error_count: int
    errors: list
    triggered_by: str


class RoleUpdate(BaseModel):
    role: str = Field(pattern="^(user|organizer|admin)$")


class UserAdminUpdate(BaseModel):
    role: str | None = Field(None, pattern="^(user|organizer|admin)$")
    is_active: bool | None = None


class ChangeOut(ORM):
    id: int
    field_name: str
    old_value: str | None
    new_value: str | None
    changed_by: str
    changed_at: datetime


TokenOut.model_rebuild()
WinnerOut.model_rebuild()
