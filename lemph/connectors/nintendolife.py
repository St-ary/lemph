"""Nintendo Life connector — Nintendo news and reviews RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.nintendolife.com/feeds/latest", "nintendo"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "nintendolife",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="nintendolife",
        author_fallback="Nintendo Life",
        enrich_cap=15,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('gaming', 'games', 'nintendo'),
    )
