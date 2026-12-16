"""STAT News connector — Biotech, pharma, public health, and medical research reporting from STAT News."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.statnews.com/feed/', 'health'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "statnews",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="statnews",
        author_fallback='STAT News',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'health', 'medicine', 'science'),
    )
