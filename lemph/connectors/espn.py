"""ESPN connector — Sports news, scores, analysis, and highlights across the NFL, NBA, MLB, NHL, and college sports from ESPN."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.espn.com/espn/rss/news', 'sports'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "espn",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="espn",
        author_fallback='ESPN',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('sports', 'news', 'football', 'basketball'),
    )
