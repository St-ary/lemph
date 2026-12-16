"""Forbes connector — Business, technology, money, leadership, and entrepreneurship coverage from Forbes."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.forbes.com/business/feed/', 'business'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "forbes",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="forbes",
        author_fallback='Forbes',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'business', 'finance', 'leadership'),
    )
