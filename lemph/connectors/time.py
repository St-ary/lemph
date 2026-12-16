"""TIME connector — World news, politics, business, health, science, and entertainment from TIME."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://time.com/feed/', 'news'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "time",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="time",
        author_fallback='TIME',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world'),
    )
