"""NBC News connector — top stories RSS feed with article pages."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://feeds.nbcnews.com/nbcnews/public/news", "top"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "nbcnews",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="nbcnews",
        author_fallback="NBC News",
        enrich_cap=20,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=("news",),
    )
