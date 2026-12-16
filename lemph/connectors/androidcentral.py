"""Android Central connector — Android news, reviews, and guides RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.androidcentral.com/feed", "android"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "androidcentral",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="androidcentral",
        author_fallback="Android Central",
        enrich_cap=20,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'android', 'tech'),
    )
