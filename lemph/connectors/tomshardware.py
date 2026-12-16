"""Tom's Hardware connector — PC hardware, CPUs, GPUs, reviews, builds, and technology news from Tom’s Hardware."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.tomshardware.com/feeds.xml', 'hardware'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "tomshardware",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="tomshardware",
        author_fallback="Tom's Hardware",
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'hardware', 'reviews'),
    )
