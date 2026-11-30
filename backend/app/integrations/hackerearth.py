"""HackerEarth — MANUAL-ONLY source.

HackerEarth's public APIs do not cover hackathon listings. Manual entry required.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class HackerearthIntegration(ManualOnlyIntegration):
    key = "hackerearth"
    name = "HackerEarth"
    website = 'https://www.hackerearth.com'
    manual_reason = "HackerEarth's public APIs do not cover hackathon listings. Manual entry required."
