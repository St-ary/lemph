"""Digital Trends connector — Technology, mobile, computing, gaming, entertainment, and product reviews from Digital Trends."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.digitaltrends.com/feed/', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "digitaltrends",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="digitaltrends",
        author_fallback='Digital Trends',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'reviews'),
    )
