"""TechRadar connector — Technology news, product reviews, buying guides, and how-tos from TechRadar."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.techradar.com/rss', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "techradar",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="techradar",
        author_fallback='TechRadar',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'reviews'),
    )
