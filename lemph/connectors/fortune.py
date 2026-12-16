"""Fortune connector — Business, finance, technology, leadership, and global economy coverage from Fortune."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://fortune.com/feed/', 'business'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "fortune",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="fortune",
        author_fallback='Fortune',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'business', 'finance', 'leadership'),
    )
