"""CNBC connector — Markets, investing, technology, personal finance, and economy news from CNBC."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.cnbc.com/id/100003114/device/rss/rss.html', 'top'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "cnbc",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="cnbc",
        author_fallback='CNBC',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'business', 'finance', 'markets'),
    )
