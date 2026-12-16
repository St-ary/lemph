"""SB Nation connector — Sports news, team communities, analysis, and commentary from SB Nation."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.sbnation.com/rss/index.xml', 'sports'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "sbnation",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="sbnation",
        author_fallback='SB Nation',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('sports', 'news', 'analysis'),
    )
