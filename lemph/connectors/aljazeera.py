"""Al Jazeera connector — breaking world news RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.aljazeera.com/xml/rss/all.xml", "world"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "aljazeera",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="aljazeera",
        author_fallback="Al Jazeera",
        enrich_cap=20,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=("news", "world"),
    )
