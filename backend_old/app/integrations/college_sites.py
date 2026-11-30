"""College hackathon websites — MANUAL-ONLY source.

Each site differs; use the iCal feed integration where a college publishes a calendar, otherwise manual entry.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class CollegeSitesIntegration(ManualOnlyIntegration):
    key = "college_sites"
    name = "College hackathon websites"
    website = None
    manual_reason = 'Each site differs; use the iCal feed integration where a college publishes a calendar, otherwise manual entry.'
