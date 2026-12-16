"""PC Gamer connector — PC gaming news and reviews RSS feed with full article bodies."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.pcgamer.com/rss/", "gaming"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "pcgamer",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="pcgamer",
        author_fallback="PC Gamer",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=("gaming", "games"),
    )
