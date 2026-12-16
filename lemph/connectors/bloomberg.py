"""Bloomberg connector — Markets, business, technology, politics, and global finance news from Bloomberg."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://feeds.bloomberg.com/markets/news.rss', 'markets'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "bloomberg",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="bloomberg",
        author_fallback='Bloomberg',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'business', 'finance', 'markets'),
    )
