"""Devpost — MANUAL-ONLY source.

Devpost does not publish a documented public API for hackathon listings. Add events manually or request a partnership.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class DevpostIntegration(ManualOnlyIntegration):
    key = "devpost"
    name = "Devpost"
    website = 'https://devpost.com'
    manual_reason = 'Devpost does not publish a documented public API for hackathon listings. Add events manually or request a partnership.'
