"""Half Baked Harvest connector — Seasonal recipes, cozy dinners, holiday meals, and baking ideas from Half Baked Harvest."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.halfbakedharvest.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "halfbakedharvest",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="halfbakedharvest",
        author_fallback='Half Baked Harvest',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking'),
    )
