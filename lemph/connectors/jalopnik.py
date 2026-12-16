"""Jalopnik connector — Car news, reviews, automotive culture, tips, and features from Jalopnik."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://jalopnik.com/rss', 'autos'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "jalopnik",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="jalopnik",
        author_fallback='Jalopnik',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'cars', 'auto'),
    )
