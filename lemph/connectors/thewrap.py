"""TheWrap connector — Entertainment, film, TV, streaming, and media business news from TheWrap."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.thewrap.com/feed/', 'film'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "thewrap",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="thewrap",
        author_fallback='TheWrap',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'film', 'tv', 'news'),
    )
