"""Skinnytaste connector — Healthy, lightened-up recipes, meal plans, and cooking ideas from Skinnytaste."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.skinnytaste.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "skinnytaste",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="skinnytaste",
        author_fallback='Skinnytaste',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'healthy'),
    )
