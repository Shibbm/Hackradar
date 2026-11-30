"""Scheduled jobs (APScheduler). Enabled with ENABLE_SCHEDULER=true.

Run a single web instance with the scheduler on, or run `python -m app.worker`
as a dedicated worker process (recommended on Render/Railway).
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.integrations import REGISTRY
from app.models import Source
from app.services import notifications

log = logging.getLogger("hackradar.scheduler")


def job_refresh_statuses() -> None:
    with SessionLocal() as db:
        n = notifications.refresh_all_statuses(db)
        log.info("status refresh: %s events changed", n)


def job_ingest_all() -> None:
    with SessionLocal() as db:
        for src in db.scalars(select(Source).where(Source.is_enabled.is_(True))):
            cls = REGISTRY.get(src.key)
            if not cls or cls.method.value == "manual_only":
                continue
            entry = cls(src).run(db, triggered_by="scheduler")
            log.info("ingest %s: %s (+%s ~%s dup=%s flag=%s err=%s)", src.key, entry.status, entry.created_count,
                     entry.updated_count, entry.duplicate_count, entry.flagged_count, entry.error_count)


def job_deadline_notifications() -> None:
    with SessionLocal() as db:
        notifications.notify_deadlines(db)
        notifications.deliver_pending_emails(db)


def build_scheduler() -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone="UTC", job_defaults={"coalesce": True, "max_instances": 1})
    sched.add_job(job_refresh_statuses, "interval", minutes=settings.STATUS_REFRESH_MINUTES, id="statuses")
    sched.add_job(job_ingest_all, "interval", hours=settings.INGESTION_INTERVAL_HOURS, id="ingest")
    sched.add_job(job_deadline_notifications, "cron", hour=3, minute=30, id="deadlines")
    return sched
