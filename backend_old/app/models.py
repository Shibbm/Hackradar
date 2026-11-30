"""SQLAlchemy ORM models — the HackRadar relational schema (MySQL 8 target).

One canonical `hackathons` row can be referenced by many `event_sources` rows,
so the same event listed on several platforms stays a single record.
"""
from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Enum, ForeignKey, Index, Integer, Numeric,
    String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.db.types import UTCDateTime, utcnow


def _enum(cls):
    # Stored as VARCHAR + CHECK for portability and painless future additions.
    return Enum(cls, native_enum=False, length=32, values_callable=lambda e: [m.value for m in e],
                validate_strings=True)


class RegistrationStatus(str, enum.Enum):
    NOT_OPEN = "not_open"
    OPEN = "open"
    CLOSING_SOON = "closing_soon"
    CLOSED = "closed"
    UNKNOWN = "unknown"


class EventStatus(str, enum.Enum):
    UPCOMING = "upcoming"
    ONGOING = "ongoing"
    COMPLETED = "completed"
    UNKNOWN = "unknown"


class VerificationStatus(str, enum.Enum):
    UNVERIFIED = "unverified"
    PENDING_REVIEW = "pending_review"
    VERIFIED = "verified"
    REJECTED = "rejected"
    EXPIRED = "expired"


class ParticipationMode(str, enum.Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    HYBRID = "hybrid"
    UNKNOWN = "unknown"


class ApplicationStatus(str, enum.Enum):
    INTERESTED = "interested"
    TEAM_FORMED = "team_formed"
    REGISTERED = "registered"
    WORKING = "working_on_project"
    SUBMITTED = "submitted"
    SHORTLISTED = "shortlisted"
    WINNER = "winner"
    NOT_SELECTED = "not_selected"


class IngestionMethod(str, enum.Enum):
    OFFICIAL_API = "official_api"
    AUTHORIZED_FEED = "authorized_feed"
    MANUAL_ONLY = "manual_only"


class SubmissionStatus(str, enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class VerificationKind(str, enum.Enum):
    EVENT_DETAILS = "event_details"
    DUPLICATE = "duplicate"
    MISSING_DATES = "missing_dates"
    WINNERS = "winners"


class QueueStatus(str, enum.Enum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow, nullable=False)


# ---------------------------------------------------------------- users & roles
class Role(Base):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)  # user | organizer | admin
    description: Mapped[str | None] = mapped_column(String(255))


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    bio: Mapped[str | None] = mapped_column(Text)
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id", ondelete="RESTRICT"), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    role: Mapped[Role] = relationship(lazy="joined")
    preferences: Mapped[UserPreference | None] = relationship(back_populates="user", uselist=False,
                                                               cascade="all, delete-orphan")

    @property
    def role_name(self) -> str:
        return self.role.name


class UserPreference(TimestampMixin, Base):
    __tablename__ = "user_preferences"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    skills: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    preferred_domains: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # domain slugs
    preferred_locations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    preferred_modes: Mapped[list] = mapped_column(JSON, default=list, nullable=False)  # online/offline/hybrid
    notify_new_in_domains: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_deadlines: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_saved_updates: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped[User] = relationship(back_populates="preferences")


# ---------------------------------------------------------- organizers/sources
class Organizer(TimestampMixin, Base):
    __tablename__ = "organizers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    website: Mapped[str | None] = mapped_column(String(500))
    contact_email: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(String(500))


class Source(TimestampMixin, Base):
    __tablename__ = "sources"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)  # e.g. "devpost"
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    website: Mapped[str | None] = mapped_column(String(500))
    ingestion_method: Mapped[IngestionMethod] = mapped_column(_enum(IngestionMethod), nullable=False)
    integration_module: Mapped[str | None] = mapped_column(String(100))
    config: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # non-secret config (feed URLs)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_success_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_error: Mapped[str | None] = mapped_column(Text)


# --------------------------------------------------------------------- domains
class Domain(Base):
    __tablename__ = "domains"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)


class HackathonDomain(Base):
    __tablename__ = "hackathon_domains"
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), primary_key=True)
    domain_id: Mapped[int] = mapped_column(ForeignKey("domains.id", ondelete="CASCADE"), primary_key=True, index=True)


# ------------------------------------------------------------------ hackathons
class Hackathon(TimestampMixin, Base):
    __tablename__ = "hackathons"
    __table_args__ = (
        CheckConstraint("team_min_size IS NULL OR team_min_size >= 1", name="ck_team_min_positive"),
        CheckConstraint("team_max_size IS NULL OR team_min_size IS NULL OR team_max_size >= team_min_size",
                        name="ck_team_range"),
        CheckConstraint("prize_pool IS NULL OR prize_pool >= 0", name="ck_prize_nonneg"),
        Index("ix_hackathons_status_combo", "event_status", "registration_status"),
        Index("ix_hackathons_event_start", "event_start"),
        Index("ix_hackathons_reg_deadline", "registration_deadline"),
        Index("ix_hackathons_country_mode", "country", "participation_mode"),
        Index("ix_hackathons_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(280), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)  # short summary only; never full copied text
    organizer_id: Mapped[int | None] = mapped_column(ForeignKey("organizers.id", ondelete="SET NULL"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False, index=True)

    official_url: Mapped[str | None] = mapped_column(String(500))
    official_url_normalized: Mapped[str | None] = mapped_column(String(500), index=True)
    registration_url: Mapped[str | None] = mapped_column(String(500))
    registration_url_normalized: Mapped[str | None] = mapped_column(String(500), index=True)
    banner_url: Mapped[str | None] = mapped_column(String(500))

    registration_start: Mapped[datetime | None] = mapped_column(UTCDateTime)
    registration_deadline: Mapped[datetime | None] = mapped_column(UTCDateTime)
    event_start: Mapped[datetime | None] = mapped_column(UTCDateTime)
    event_end: Mapped[datetime | None] = mapped_column(UTCDateTime)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)

    prize_pool: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    prize_currency: Mapped[str | None] = mapped_column(String(3))
    prize_pool_usd: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), index=True)  # for sorting across currencies
    prize_details: Mapped[str | None] = mapped_column(Text)

    location: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(120), index=True)
    country: Mapped[str | None] = mapped_column(String(80))
    participation_mode: Mapped[ParticipationMode] = mapped_column(_enum(ParticipationMode),
                                                                   default=ParticipationMode.UNKNOWN, nullable=False)
    team_min_size: Mapped[int | None] = mapped_column(Integer)
    team_max_size: Mapped[int | None] = mapped_column(Integer)
    eligibility: Mapped[str | None] = mapped_column(Text)
    problem_statements: Mapped[list | None] = mapped_column(JSON)
    schedule: Mapped[list | None] = mapped_column(JSON)  # [{"label":..., "at": iso}]

    registration_status: Mapped[RegistrationStatus] = mapped_column(
        _enum(RegistrationStatus), default=RegistrationStatus.UNKNOWN, nullable=False)
    event_status: Mapped[EventStatus] = mapped_column(_enum(EventStatus), default=EventStatus.UNKNOWN, nullable=False)
    verification_status: Mapped[VerificationStatus] = mapped_column(
        _enum(VerificationStatus), default=VerificationStatus.UNVERIFIED, nullable=False, index=True)
    needs_verification: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    last_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    organizer: Mapped[Organizer | None] = relationship(lazy="joined")
    source: Mapped[Source] = relationship(lazy="joined")
    domains: Mapped[list[Domain]] = relationship(secondary="hackathon_domains", lazy="selectin",
                                                 order_by="Domain.name")
    event_sources: Mapped[list[EventSource]] = relationship(back_populates="hackathon", cascade="all, delete-orphan",
                                                            lazy="selectin")
    winners: Mapped[list[EventWinner]] = relationship(back_populates="hackathon", cascade="all, delete-orphan",
                                                      lazy="selectin")


class EventSource(TimestampMixin, Base):
    """A listing of a canonical hackathon on a specific source."""
    __tablename__ = "event_sources"
    __table_args__ = (UniqueConstraint("source_id", "external_id", name="uq_event_source_external"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False)
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    raw_hash: Mapped[str | None] = mapped_column(String(64))  # change detection, not raw content storage
    collected_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    hackathon: Mapped[Hackathon] = relationship(back_populates="event_sources")
    source: Mapped[Source] = relationship(lazy="joined")


# ------------------------------------------------------------ user activities
class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "hackathon_id", name="uq_bookmark"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)

    hackathon: Mapped[Hackathon] = relationship(lazy="joined")


class Application(TimestampMixin, Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "hackathon_id", name="uq_application"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[ApplicationStatus] = mapped_column(_enum(ApplicationStatus), default=ApplicationStatus.INTERESTED,
                                                      nullable=False)
    team_name: Mapped[str | None] = mapped_column(String(120))
    project_name: Mapped[str | None] = mapped_column(String(200))
    project_url: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[str | None] = mapped_column(Text)

    hackathon: Mapped[Hackathon] = relationship(lazy="joined")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key", name="uq_notification_dedupe"),
        Index("ix_notifications_user_read", "user_id", "is_read"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    hackathon_id: Mapped[int | None] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(40), nullable=False)  # new_in_domain | registration_open | deadline | update | date_change
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(String(16), default="in_app", nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(120), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    emailed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


# ----------------------------------------------------------- results/archive
class EventWinner(TimestampMixin, Base):
    __tablename__ = "event_winners"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("event_projects.id", ondelete="SET NULL"))
    position: Mapped[str] = mapped_column(String(80), nullable=False)  # "1st", "Best AI Hack"
    team_name: Mapped[str] = mapped_column(String(200), nullable=False)
    prize_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    prize_currency: Mapped[str | None] = mapped_column(String(3))
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)  # official announcement
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    hackathon: Mapped[Hackathon] = relationship(back_populates="winners")
    project: Mapped[EventProject | None] = relationship(lazy="joined")


class EventProject(TimestampMixin, Base):
    __tablename__ = "event_projects"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    github_url: Mapped[str | None] = mapped_column(String(500))
    demo_url: Mapped[str | None] = mapped_column(String(500))
    source_url: Mapped[str | None] = mapped_column(String(500))


# --------------------------------------------------------- ops / audit tables
class IngestionLog(Base):
    __tablename__ = "ingestion_logs"
    __table_args__ = (Index("ix_ingestion_source_started", "source_id", "started_at"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), nullable=False)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    status: Mapped[str] = mapped_column(String(16), default="running", nullable=False)  # running|success|partial|failed|skipped
    fetched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    flagged_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    errors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    triggered_by: Mapped[str] = mapped_column(String(32), default="scheduler", nullable=False)

    source: Mapped[Source] = relationship(lazy="joined")


class EventChangeHistory(Base):
    __tablename__ = "event_change_history"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text)
    new_value: Mapped[str | None] = mapped_column(Text)
    changed_by: Mapped[str] = mapped_column(String(64), nullable=False)  # "admin:3", "ingestion:kaggle", "status_engine"
    changed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class OrganizerSubmission(TimestampMixin, Base):
    __tablename__ = "organizer_submissions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    submitted_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)  # validated HackathonIn
    status: Mapped[SubmissionStatus] = mapped_column(_enum(SubmissionStatus), default=SubmissionStatus.PENDING,
                                                     nullable=False, index=True)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    review_notes: Mapped[str | None] = mapped_column(Text)
    hackathon_id: Mapped[int | None] = mapped_column(ForeignKey("hackathons.id", ondelete="SET NULL"))


class AdminVerification(TimestampMixin, Base):
    """The admin verification queue: uncertain duplicates, missing dates, detail checks."""
    __tablename__ = "admin_verification"
    __table_args__ = (Index("ix_admin_verification_status_kind", "status", "kind"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[VerificationKind] = mapped_column(_enum(VerificationKind), nullable=False)
    status: Mapped[QueueStatus] = mapped_column(_enum(QueueStatus), default=QueueStatus.OPEN, nullable=False)
    hackathon_id: Mapped[int] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_hackathon_id: Mapped[int | None] = mapped_column(ForeignKey("hackathons.id", ondelete="CASCADE"))
    score: Mapped[float | None] = mapped_column(Numeric(5, 4))
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    resolution: Mapped[str | None] = mapped_column(String(32))  # merged | kept_separate | verified | rejected
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    hackathon: Mapped[Hackathon] = relationship(foreign_keys=[hackathon_id], lazy="joined")
    candidate: Mapped[Hackathon | None] = relationship(foreign_keys=[candidate_hackathon_id], lazy="joined")
