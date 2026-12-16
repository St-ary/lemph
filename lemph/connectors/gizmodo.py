"""Gizmodo connector — Technology, science, AI, gadgets, and culture news from Gizmodo."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://gizmodo.com/feed', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "gizmodo",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="gizmodo",
        author_fallback='Gizmodo',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'science'),
    )
