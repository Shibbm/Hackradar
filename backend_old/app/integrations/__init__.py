"""Registry of source integrations. One module per source."""
from app.integrations.base import BaseIntegration
from app.integrations.college_sites import CollegeSitesIntegration
from app.integrations.devfolio import DevfolioIntegration
from app.integrations.devpost import DevpostIntegration
from app.integrations.dorahacks import DorahacksIntegration
from app.integrations.government import GovernmentIntegration
from app.integrations.hackclub import HackclubIntegration
from app.integrations.hackerearth import HackerearthIntegration
from app.integrations.ical_feed import ICalFeedIntegration
from app.integrations.kaggle import KaggleIntegration
from app.integrations.mlh import MlhIntegration
from app.integrations.organizer_submission import OrganizerSubmissionIntegration
from app.integrations.partner_feed import PartnerFeedIntegration
from app.integrations.unstop import UnstopIntegration

REGISTRY: dict[str, type[BaseIntegration]] = {cls.key: cls for cls in (
    KaggleIntegration, ICalFeedIntegration, PartnerFeedIntegration, OrganizerSubmissionIntegration,
    DevpostIntegration, UnstopIntegration, MlhIntegration, DevfolioIntegration, HackerearthIntegration,
    DorahacksIntegration, HackclubIntegration, CollegeSitesIntegration, GovernmentIntegration,
)}

# Admin-only source for manually entered events and demo data.
MANUAL_SOURCE_KEY = "manual"


def get_integration(key: str) -> type[BaseIntegration] | None:
    return REGISTRY.get(key)
