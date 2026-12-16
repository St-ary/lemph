"""XDA Developers connector — technology, Android, and developer news RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.xda-developers.com/feed/", "tech"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "xda",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="xda",
        author_fallback="XDA Developers",
        enrich_cap=8,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'tech'),
    )
