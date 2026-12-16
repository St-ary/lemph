"""GamesRadar+ connector — gaming and entertainment news RSS feed with full article bodies."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.gamesradar.com/rss/", "games"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "gamesradar",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="gamesradar",
        author_fallback="GamesRadar+",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=('gaming', 'games'),
    )
