"""Wired connector — technology, science, security, business, and culture feeds."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.wired.com/feed/rss", "top"),
    ("https://www.wired.com/feed/category/security/latest/rss", "security"),
    ("https://www.wired.com/feed/category/business/latest/rss", "business"),
    ("https://www.wired.com/feed/category/science/latest/rss", "science"),
    ("https://www.wired.com/feed/category/culture/latest/rss", "culture"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "wired",
        FEEDS,
        quick=quick,
        quick_feed_count=2,
        tag="wired",
        author_fallback="WIRED",
        enrich_cap=45,
        quick_enrich_cap=3,
        limit=limit,
    )
