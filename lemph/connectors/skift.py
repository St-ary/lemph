"""Skift connector — Travel industry news, airline and hotel trends, tourism, and travel business intelligence from Skift."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://skift.com/feed/', 'travel'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "skift",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="skift",
        author_fallback='Skift',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('travel', 'news', 'business'),
    )
