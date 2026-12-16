"""Women's Health connector — Fitness, health, nutrition, beauty, and wellness advice from Women’s Health."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.womenshealthmag.com/rss/all.xml/', 'health'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "womenshealth",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="womenshealth",
        author_fallback="Women's Health",
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'health', 'fitness', 'wellness'),
    )
