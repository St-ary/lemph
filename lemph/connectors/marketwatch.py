"""MarketWatch connector — Stock market, investing, personal finance, and economic news from MarketWatch."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://feeds.content.dowjones.io/public/rss/mw_topstories', 'markets'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "marketwatch",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="marketwatch",
        author_fallback='MarketWatch',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'finance', 'markets', 'investing'),
    )
