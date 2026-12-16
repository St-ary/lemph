"""Yahoo Sports connector — NFL, NBA, MLB, college sports, fantasy advice, and sports news from Yahoo Sports."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://sports.yahoo.com/rss/', 'sports'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "yahoosports",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="yahoosports",
        author_fallback='Yahoo Sports',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('sports', 'news', 'fantasy'),
    )
