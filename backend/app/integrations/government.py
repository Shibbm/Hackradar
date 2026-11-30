"""Government innovation challenges — MANUAL-ONLY source.

Portals vary and rarely expose feeds. Manual admin entry.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class GovernmentIntegration(ManualOnlyIntegration):
    key = "government"
    name = "Government innovation challenges"
    website = None
    manual_reason = 'Portals vary and rarely expose feeds. Manual admin entry.'
