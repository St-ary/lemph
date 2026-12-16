"""Sky News connector — breaking world and UK news RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://feeds.skynews.com/feeds/rss/home.xml", "world"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "skynews",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="skynews",
        author_fallback="Sky News",
        enrich_cap=10,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'world'),
    )
