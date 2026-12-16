"""MLB.com connector — Major League Baseball news, scores, standings, stats, and schedules from MLB.com."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.mlb.com/feeds/news/rss.xml', 'baseball'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "mlb",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="mlb",
        author_fallback='MLB.com',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('sports', 'baseball', 'mlb'),
    )
