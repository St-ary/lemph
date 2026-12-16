"""Engadget connector — consumer technology news RSS feed with article pages."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.engadget.com/rss.xml", "tech"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "engadget",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="engadget",
        author_fallback="Engadget",
        enrich_cap=15,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=("news", "tech"),
    )
