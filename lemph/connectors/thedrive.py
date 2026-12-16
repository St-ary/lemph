"""The Drive connector — Automotive news, car reviews, features, culture, and buying advice from The Drive."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.thedrive.com/feed', 'autos'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "thedrive",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="thedrive",
        author_fallback='The Drive',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'cars', 'auto'),
    )
