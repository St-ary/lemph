"""BBC Sport connector — football, tennis, F1, cricket, rugby, and sports RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://feeds.bbci.co.uk/sport/rss.xml", "sport"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "bbcsport",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="bbcsport",
        author_fallback="BBC Sport",
        enrich_cap=25,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('sports', 'news'),
    )
