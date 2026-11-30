"""Unstop — MANUAL-ONLY source.

No documented public API; terms restrict automated scraping. Manual entry or partnership required.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class UnstopIntegration(ManualOnlyIntegration):
    key = "unstop"
    name = "Unstop"
    website = 'https://unstop.com'
    manual_reason = 'No documented public API; terms restrict automated scraping. Manual entry or partnership required.'
