"""DoraHacks — MANUAL-ONLY source.

No documented public listings API. Manual entry or partnership required.

This module intentionally performs no network requests. Do not add scraping or
undocumented endpoints here; if an authorized API or partnership becomes
available, implement fetch()/normalize() and change `method`.
"""
from app.integrations.base import ManualOnlyIntegration


class DorahacksIntegration(ManualOnlyIntegration):
    key = "dorahacks"
    name = "DoraHacks"
    website = 'https://dorahacks.io'
    manual_reason = 'No documented public listings API. Manual entry or partnership required.'
