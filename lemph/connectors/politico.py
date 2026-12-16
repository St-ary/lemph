"""Politico connector — Politics, policy, Congress, campaigns, and government news from Politico."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://rss.politico.com/politics-news.xml', 'politics'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "politico",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="politico",
        author_fallback='Politico',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'politics', 'policy'),
    )
