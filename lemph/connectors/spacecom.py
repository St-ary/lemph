"""Space.com connector — astronomy, spaceflight, and science news feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.space.com/feeds/all", "space"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    # The full-content feed already includes long article bodies.
    return fetch_feeds(
        "spacecom",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="spacecom",
        author_fallback="Space.com",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=("space", "science", "news"),
    )
