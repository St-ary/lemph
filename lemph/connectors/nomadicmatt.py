"""Nomadic Matt connector — travel tips, destination guides, and travel news RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.nomadicmatt.com/travel-blog/feed/", "travel"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "nomadicmatt",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="nomadicmatt",
        author_fallback="Nomadic Matt",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=('travel', 'guides'),
    )
