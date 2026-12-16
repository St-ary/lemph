"""MacRumors connector — Apple news and rumors RSS feed with article pages."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.macrumors.com/feed/", "apple"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "macrumors",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="macrumors",
        author_fallback="MacRumors",
        enrich_cap=20,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'apple', 'tech'),
    )
