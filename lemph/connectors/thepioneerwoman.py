"""The Pioneer Woman connector — Home cooking recipes, country living, home ideas, and family lifestyle from The Pioneer Woman."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.thepioneerwoman.com/rss/all.xml/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "thepioneerwoman",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="thepioneerwoman",
        author_fallback='The Pioneer Woman',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'home'),
    )
