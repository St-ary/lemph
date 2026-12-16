"""Eurogamer connector — Video game news, reviews, features, guides, and videos from Eurogamer."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.eurogamer.net/feed', 'games'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "eurogamer",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="eurogamer",
        author_fallback='Eurogamer',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('games', 'entertainment', 'reviews'),
    )
