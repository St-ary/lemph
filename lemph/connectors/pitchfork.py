"""Pitchfork connector — music news RSS feed with article pages."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://pitchfork.com/rss/news/", "music"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "pitchfork",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="pitchfork",
        author_fallback="Pitchfork",
        enrich_cap=15,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=("music", "news"),
    )
