"""Condé Nast Traveler connector — Destination guides, hotel reviews, travel tips, and style from Condé Nast Traveler."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.cntraveler.com/feed/rss', 'travel'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "cntraveler",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="cntraveler",
        author_fallback='Condé Nast Traveler',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('travel', 'destinations', 'guides'),
    )
