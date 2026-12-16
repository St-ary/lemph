"""Consequence connector — Music, film, TV news, reviews, interviews, and entertainment coverage from Consequence."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://consequence.net/feed/', 'music'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "consequence",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="consequence",
        author_fallback='Consequence',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('music', 'entertainment', 'news', 'culture'),
    )
