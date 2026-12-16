"""Sky Sports connector — Football, F1, cricket, rugby, tennis, golf, and sports news from Sky Sports."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.skysports.com/rss/12040', 'sports'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "skysports",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="skysports",
        author_fallback='Sky Sports',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('sports', 'news'),
    )
