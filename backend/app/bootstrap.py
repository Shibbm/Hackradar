"""Idempotent reference data: roles, domains, sources, initial admin."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.integrations import MANUAL_SOURCE_KEY, REGISTRY
from app.models import Domain, IngestionMethod, Role, Source, User, UserPreference
from app.services.normalize import slugify

ROLES = {"user": "Participant", "organizer": "Can submit events", "admin": "Full administrative access"}
DOMAINS = ["Artificial Intelligence", "Machine Learning", "Web Development", "App Development", "Blockchain",
           "Cybersecurity", "Data Science", "Cloud Computing", "IoT", "Robotics", "Open Innovation", "Hardware",
           "FinTech", "Healthcare", "Sustainability"]


def ensure_reference_data(db: Session) -> None:
    for name, desc in ROLES.items():
        if not db.scalar(select(Role).where(Role.name == name)):
            db.add(Role(name=name, description=desc))
    for name in DOMAINS:
        slug = "iot" if name == "IoT" else "fintech" if name == "FinTech" else slugify(name)
        if not db.scalar(select(Domain).where(Domain.slug == slug)):
            db.add(Domain(name=name, slug=slug))
    if not db.scalar(select(Source).where(Source.key == MANUAL_SOURCE_KEY)):
        db.add(Source(key=MANUAL_SOURCE_KEY, name="HackRadar Admin (manual entry)",
                      ingestion_method=IngestionMethod.MANUAL_ONLY, is_enabled=True,
                      notes="Events entered or verified by HackRadar admins.", config={}))
    for key, cls in REGISTRY.items():
        if not db.scalar(select(Source).where(Source.key == key)):
            db.add(Source(key=key, name=cls.name, website=cls.website, ingestion_method=cls.method,
                          integration_module=f"app.integrations.{cls.__module__.rsplit('.', 1)[-1]}",
                          is_enabled=False, notes=cls.manual_reason, config={}))
    db.commit()

    if settings.INITIAL_ADMIN_EMAIL and settings.INITIAL_ADMIN_PASSWORD:
        if not db.scalar(select(User).where(User.email == settings.INITIAL_ADMIN_EMAIL.lower())):
            admin_role = db.scalar(select(Role).where(Role.name == "admin"))
            u = User(email=settings.INITIAL_ADMIN_EMAIL.lower(), full_name="HackRadar Admin",
                     hashed_password=hash_password(settings.INITIAL_ADMIN_PASSWORD), role_id=admin_role.id)
            u.preferences = UserPreference()
            db.add(u)
            db.commit()
