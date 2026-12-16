"""Billboard connector — Music news, charts, album and song releases, and music business coverage from Billboard."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.billboard.com/feed/', 'music'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "billboard",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="billboard",
        author_fallback='Billboard',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'music', 'charts'),
    )
