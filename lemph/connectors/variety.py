"""Variety connector — Film, TV, music, awards, and entertainment business news from Variety."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://variety.com/feed/', 'entertainment'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "variety",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="variety",
        author_fallback='Variety',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'film', 'tv', 'music'),
    )
