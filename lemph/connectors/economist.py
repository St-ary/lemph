"""The Economist connector — Global affairs, business, finance, science, and culture analysis from The Economist."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.economist.com/finance-and-economics/rss.xml', 'finance'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "economist",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="economist",
        author_fallback='The Economist',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'business', 'finance', 'world'),
    )
