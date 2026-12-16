"""Business Insider connector — Business, finance, tech, markets, retail, and lifestyle news from Business Insider."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://feeds.businessinsider.com/custom/all', 'business'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "businessinsider",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="businessinsider",
        author_fallback='Business Insider',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'business', 'finance'),
    )
