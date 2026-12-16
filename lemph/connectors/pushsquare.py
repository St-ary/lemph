"""Push Square connector — PlayStation news, PS5 reviews, guides, features, and game releases from Push Square."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.pushsquare.com/feeds/latest', 'games'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "pushsquare",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="pushsquare",
        author_fallback='Push Square',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('games', 'news', 'playstation'),
    )
