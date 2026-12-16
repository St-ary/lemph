"""The Hill connector — Congress, campaigns, policy, business, and health news from The Hill."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://thehill.com/feed/', 'politics'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "thehill",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="thehill",
        author_fallback='The Hill',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'politics', 'policy'),
    )
