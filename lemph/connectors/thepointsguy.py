"""The Points Guy connector — Travel credit cards, points and miles, flight deals, and trip planning advice from The Points Guy."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://thepointsguy.com/feed/', 'travel'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "thepointsguy",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="thepointsguy",
        author_fallback='The Points Guy',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('travel', 'points', 'credit-cards', 'guides'),
    )
