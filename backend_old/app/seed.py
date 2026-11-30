"""DEMO seed data. Every record is flagged is_demo=True, titled "[DEMO] ...",
uses example.com URLs and fictional organizers. Never present as real events.

Usage:  python -m app.seed           (adds demo data + demo accounts)
        python -m app.seed --purge   (removes demo hackathons and demo accounts)
"""
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import delete, select

from app.bootstrap import ensure_reference_data
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import EventProject, EventSource, EventWinner, Hackathon, Role, Source, User, UserPreference
from app.schemas import HackathonIn
from app.services.hackathons import create_hackathon

D = timedelta(days=1)


def demo_events(now: datetime) -> list[dict]:
    return [
        dict(title="AI Agents Sprint", organizer_name="Demo Org: Nimbus Labs", domains=["artificial-intelligence", "machine-learning"],
             registration_start=now - 10 * D, registration_deadline=now + 12 * D, event_start=now + 20 * D, event_end=now + 22 * D,
             participation_mode="online", location="Online", country=None, prize_pool=Decimal("15000"), prize_currency="USD",
             team_min_size=1, team_max_size=4, eligibility="Open to students and professionals worldwide."),
        dict(title="GreenGrid Climate Hack", organizer_name="Demo Org: Terra Collective", domains=["sustainability", "iot"],
             registration_start=now - 20 * D, registration_deadline=now + 2 * D, event_start=now + 9 * D, event_end=now + 11 * D,
             participation_mode="hybrid", location="Bengaluru, India", city="Bengaluru", country="India",
             prize_pool=Decimal("500000"), prize_currency="INR", team_min_size=2, team_max_size=5,
             eligibility="Undergraduate students in India."),
        dict(title="ChainBuilders Web3 Weekend", organizer_name="Demo Org: Ledgerly", domains=["blockchain", "fintech"],
             registration_start=now - 15 * D, registration_deadline=now - 2 * D, event_start=now - 1 * D, event_end=now + 1 * D,
             participation_mode="offline", location="Berlin, Germany", city="Berlin", country="Germany",
             prize_pool=Decimal("20000"), prize_currency="EUR", team_min_size=1, team_max_size=4),
        dict(title="CampusCode 24h", organizer_name="Demo Org: Riverdale Institute ACM", domains=["web-development", "app-development", "open-innovation"],
             registration_start=now + 5 * D, registration_deadline=now + 25 * D, event_start=now + 32 * D, event_end=now + 33 * D,
             participation_mode="offline", location="Ghaziabad, India", city="Ghaziabad", country="India",
             prize_pool=Decimal("100000"), prize_currency="INR", team_min_size=2, team_max_size=4,
             eligibility="College students; valid student ID required."),
        dict(title="SecureStack CTF & Hack", organizer_name="Demo Org: Bastion Security", domains=["cybersecurity", "cloud-computing"],
             registration_start=now - 30 * D, registration_deadline=now + 6 * D, event_start=now + 14 * D, event_end=now + 15 * D,
             participation_mode="online", location="Online", prize_pool=Decimal("8000"), prize_currency="USD",
             team_min_size=1, team_max_size=3),
        dict(title="MedTech Innovation Challenge", organizer_name="Demo Org: Helix Health", domains=["healthcare", "data-science"],
             registration_start=now - 60 * D, registration_deadline=now - 40 * D, event_start=now - 30 * D, event_end=now - 28 * D,
             participation_mode="hybrid", location="Singapore", city="Singapore", country="Singapore",
             prize_pool=Decimal("25000"), prize_currency="SGD", team_min_size=2, team_max_size=5),
        dict(title="RoboRumble Hardware Jam", organizer_name="Demo Org: Gearworks", domains=["robotics", "hardware", "iot"],
             registration_start=None, registration_deadline=None, event_start=now + 45 * D, event_end=now + 47 * D,
             participation_mode="offline", location="Austin, USA", city="Austin", country="USA",
             eligibility="Dates partially announced — registration window not yet published."),
        dict(title="DataDive Open Analytics", organizer_name="Demo Org: Nimbus Labs", domains=["data-science", "machine-learning"],
             registration_start=now - 5 * D, registration_deadline=now + 30 * D, event_start=now - 5 * D, event_end=now + 40 * D,
             participation_mode="online", location="Online", prize_pool=Decimal("3000"), prize_currency="USD",
             team_min_size=1, team_max_size=2),
    ]


def seed() -> None:
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    with SessionLocal() as db:
        ensure_reference_data(db)
        manual = db.scalar(select(Source).where(Source.key == "manual"))
        for i, ev in enumerate(demo_events(now), 1):
            title = f"[DEMO] {ev.pop('title')}"
            if db.scalar(select(Hackathon.id).where(Hackathon.title == title)):
                continue
            slug = title.lower().replace("[demo] ", "").replace(" ", "-")
            data = HackathonIn(title=title, official_url=f"https://example.com/demo/{slug}",
                               registration_url=f"https://example.com/demo/{slug}/register",
                               description="DEMO listing for local development. This is not a real event.",
                               timezone="UTC", **ev)
            h = create_hackathon(db, data, manual, changed_by="seed", is_demo=True)
            db.add(EventSource(hackathon_id=h.id, source_id=manual.id, external_id=f"demo-{i}",
                               source_url=str(data.official_url)))
            if "MedTech" in title:
                p = EventProject(hackathon_id=h.id, name="[DEMO] PulseWatch", summary="Demo winning project.",
                                 github_url="https://github.com/example/demo-pulsewatch",
                                 source_url=str(data.official_url))
                db.add(p)
                db.flush()
                db.add(EventWinner(hackathon_id=h.id, project_id=p.id, position="1st Place", team_name="[DEMO] Team Vitals",
                                   prize_amount=Decimal("10000"), prize_currency="SGD",
                                   source_url=f"{data.official_url}/results", is_verified=True, verified_at=now))
        roles = {r.name: r for r in db.scalars(select(Role))}
        for email, name, role in (("admin@demo.hackradar.dev", "Demo Admin", "admin"),
                                  ("user@demo.hackradar.dev", "Demo User", "user")):
            if not db.scalar(select(User).where(User.email == email)):
                u = User(email=email, full_name=name, hashed_password=hash_password("DemoPass123"), role=roles[role])
                u.preferences = UserPreference(skills=["Python", "React"], preferred_domains=["artificial-intelligence"],
                                               preferred_locations=["India"], preferred_modes=["online"])
                db.add(u)
        db.commit()
    print("DEMO data seeded. Demo logins: admin@demo.hackradar.dev / user@demo.hackradar.dev  (password: DemoPass123)")


def purge() -> None:
    with SessionLocal() as db:
        n = db.execute(delete(Hackathon).where(Hackathon.is_demo.is_(True))).rowcount
        u = db.execute(delete(User).where(User.email.like("%@demo.hackradar.dev"))).rowcount
        db.commit()
    print(f"Removed {n} demo hackathons and {u} demo accounts")


if __name__ == "__main__":
    purge() if "--purge" in sys.argv else seed()
