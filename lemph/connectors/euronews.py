"""Euronews connector — European and world news, business, technology, science, and culture from Euronews."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.euronews.com/rss', 'world'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "euronews",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="euronews",
        author_fallback='Euronews',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world', 'europe'),
    )
