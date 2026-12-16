"""CBS News connector — top stories and technology RSS feeds with article pages."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.cbsnews.com/latest/rss/main", "top"),
    ("https://www.cbsnews.com/latest/rss/tech", "technology"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "cbsnews",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="cbsnews",
        author_fallback="CBS News",
        enrich_cap=20,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=("news",),
    )
