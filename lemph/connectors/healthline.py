"""Healthline connector — health news and wellness RSS feed with full article text."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.healthline.com/rss/health-news", "health"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "healthline",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="healthline",
        author_fallback="Healthline",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=('health', 'news'),
    )
