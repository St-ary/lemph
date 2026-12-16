"""Delish connector — Easy recipes, party food, holiday dishes, and kitchen ideas from Delish."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.delish.com/rss/all.xml', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "delish",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="delish",
        author_fallback='Delish',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking'),
    )
