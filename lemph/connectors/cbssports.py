"""CBS Sports connector — sports headlines RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.cbssports.com/rss/headlines/", "sports"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "cbssports",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="cbssports",
        author_fallback="CBS Sports",
        enrich_cap=25,
        quick_enrich_cap=3,
        limit=limit,
        base_tags=("sports", "news"),
    )
