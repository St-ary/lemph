"""ABC News connector — Top stories, U.S. news, world news, politics, business, and technology from ABC News."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://abcnews.go.com/abcnews/topstories', 'news'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "abcnews",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="abcnews",
        author_fallback='ABC News',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'us', 'world'),
    )
