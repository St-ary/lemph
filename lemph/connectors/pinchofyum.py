"""Pinch of Yum connector — Easy recipes, dinner ideas, and cooking guides from Pinch of Yum."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://pinchofyum.com/feed', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "pinchofyum",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="pinchofyum",
        author_fallback='Pinch of Yum',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking'),
    )
