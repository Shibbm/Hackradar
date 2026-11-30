"""Major League Hacking — MANUAL-ONLY source.

MLH does not offer a documented public events API. Add season events manually.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class MlhIntegration(ManualOnlyIntegration):
    key = "mlh"
    name = "Major League Hacking"
    website = 'https://mlh.io'
    manual_reason = 'MLH does not offer a documented public events API. Add season events manually.'
