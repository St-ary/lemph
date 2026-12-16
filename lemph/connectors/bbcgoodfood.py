"""BBC Good Food connector — Tested recipes, cooking guides, meal ideas, and food advice from BBC Good Food."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.bbcgoodfood.com/feed', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "bbcgoodfood",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="bbcgoodfood",
        author_fallback='BBC Good Food',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking'),
    )
