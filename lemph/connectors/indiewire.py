"""IndieWire connector — Film, TV, streaming, awards, reviews, and entertainment industry news from IndieWire."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.indiewire.com/feed/', 'film'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "indiewire",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="indiewire",
        author_fallback='IndieWire',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'film', 'tv'),
    )
