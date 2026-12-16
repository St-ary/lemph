"""Wirecutter connector — Independent product reviews, buying guides, and daily deals from Wirecutter."""

from __future__ import annotations

from .. import http
from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.nytimes.com/wirecutter/feed/', 'reviews'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "wirecutter",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="wirecutter",
        author_fallback='Wirecutter',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        ua=http.BROWSER_UA,
        base_tags=('shopping', 'reviews', 'deals', 'guides'),
    )
