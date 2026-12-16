"""Deadline connector — Entertainment industry news, film, TV, box office, awards, and Hollywood business from Deadline."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://deadline.com/feed/', 'film'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "deadline",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="deadline",
        author_fallback='Deadline',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'film', 'tv', 'news'),
    )
