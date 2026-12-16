"""Cookie and Kate connector — Vegetarian recipes, seasonal cooking, and easy meal ideas from Cookie and Kate."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://cookieandkate.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "cookieandkate",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="cookieandkate",
        author_fallback='Cookie and Kate',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'vegetarian'),
    )
