"""The Hollywood Reporter connector — Film, TV, music, awards, and entertainment business news from The Hollywood Reporter."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.hollywoodreporter.com/feed/', 'entertainment'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "hollywoodreporter",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="hollywoodreporter",
        author_fallback='The Hollywood Reporter',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'film', 'tv', 'music'),
    )
