"""NPR connector — public news, technology, business, and world RSS feeds."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://feeds.npr.org/1001/rss.xml", "news"),
    ("https://feeds.npr.org/1019/rss.xml", "technology"),
    ("https://feeds.npr.org/1006/rss.xml", "business"),
    ("https://feeds.npr.org/1004/rss.xml", "world"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "npr",
        FEEDS,
        quick=quick,
        quick_feed_count=2,
        tag="npr",
        author_fallback="NPR",
        enrich_cap=35,
        quick_enrich_cap=3,
        limit=limit,
    )
