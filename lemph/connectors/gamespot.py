"""GameSpot connector — Video game news, reviews, guides, videos, and deals from GameSpot."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.gamespot.com/feeds/mashup/', 'games'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "gamespot",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="gamespot",
        author_fallback='GameSpot',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('games', 'entertainment', 'reviews'),
    )
