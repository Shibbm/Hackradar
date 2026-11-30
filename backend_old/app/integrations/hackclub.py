"""Hack Club — MANUAL-ONLY source.

Not verified that an endpoint is documented for third-party use. Use manual entry until confirmed with Hack Club.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class HackclubIntegration(ManualOnlyIntegration):
    key = "hackclub"
    name = "Hack Club"
    website = 'https://hackathons.hackclub.com'
    manual_reason = 'Not verified that an endpoint is documented for third-party use. Use manual entry until confirmed with Hack Club.'
