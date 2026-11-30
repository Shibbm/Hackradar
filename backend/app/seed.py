"""Seed data is DISABLED. HackRadar now only stores real hackathons scraped by app/scraper.py.

The old demo_events() list and seed() function (which inserted "[DEMO] ..."
hackathons and demo login accounts) were removed on purpose.

Usage:  python -m app.seed --purge   (removes any leftover demo hackathons and demo accounts)
"""
import sys

from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models import User
from app.scraper import purge_demo_data


def purge() -> None:
    """Delete leftover demo hackathons, demo organizers and the two demo accounts."""
    with SessionLocal() as db:
        n = purge_demo_data(db)
        u = db.execute(delete(User).where(User.email.like("%@demo.hackradar.dev"))).rowcount
        db.commit()
    print(f"Removed {n} demo hackathons and {u} demo accounts")


if __name__ == "__main__":
    if "--purge" in sys.argv:
        purge()
    else:
        print("Seeding is disabled. Real data comes from the scraper: python -m app.scraper\n"
              "To remove old demo data run: python -m app.seed --purge")
