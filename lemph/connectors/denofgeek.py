"""Den of Geek connector — TV, film, and genre entertainment RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.denofgeek.com/feed/", "tv"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "denofgeek",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="denofgeek",
        author_fallback="Den of Geek",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=('movies', 'tv', 'entertainment'),
    )
