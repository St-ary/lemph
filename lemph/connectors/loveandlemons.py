"""Love and Lemons connector — Seasonal vegetarian recipes, dinner ideas, and cooking guides from Love and Lemons."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.loveandlemons.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "loveandlemons",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="loveandlemons",
        author_fallback='Love and Lemons',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'vegetarian'),
    )
