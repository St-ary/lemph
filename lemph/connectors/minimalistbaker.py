"""Minimalist Baker connector — Simple plant-based recipes, easy meals, and cooking tips from Minimalist Baker."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://minimalistbaker.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "minimalistbaker",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="minimalistbaker",
        author_fallback='Minimalist Baker',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'vegan'),
    )
