"""Rock Paper Shotgun connector — PC gaming news, reviews, guides, features, and hardware coverage from Rock Paper Shotgun."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.rockpapershotgun.com/feed', 'games'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "rockpapershotgun",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="rockpapershotgun",
        author_fallback='Rock Paper Shotgun',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('games', 'news', 'reviews'),
    )
