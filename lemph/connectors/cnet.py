"""CNET connector — technology news and reviews RSS feed with article pages."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.cnet.com/rss/news/", "tech"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "cnet",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="cnet",
        author_fallback="CNET",
        enrich_cap=20,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=("news", "tech"),
    )
