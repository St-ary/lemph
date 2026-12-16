"""The Washington Post connector — National, world, politics, business, technology, and health reporting from The Washington Post."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://feeds.washingtonpost.com/rss/national', 'national'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "washingtonpost",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="washingtonpost",
        author_fallback='The Washington Post',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'politics', 'world'),
    )
