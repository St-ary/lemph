"""Prevention connector — Practical health, fitness, nutrition, beauty, and wellness advice from Prevention."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.prevention.com/rss/all.xml/', 'health'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "prevention",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="prevention",
        author_fallback='Prevention',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'health', 'wellness', 'fitness'),
    )
