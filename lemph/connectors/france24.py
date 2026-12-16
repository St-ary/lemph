"""France 24 connector — International news, analysis, and world affairs from France 24."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.france24.com/en/rss', 'world'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "france24",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="france24",
        author_fallback='France 24',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world', 'europe'),
    )
