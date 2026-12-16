"""Android Authority connector — Android news, phone reviews, tips, and deals from Android Authority."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.androidauthority.com/feed/', 'android'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "androidauthority",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="androidauthority",
        author_fallback='Android Authority',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'android', 'reviews'),
    )
