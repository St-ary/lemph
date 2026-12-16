"""Bon Appétit connector — recipes, cooking, and food culture RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.bonappetit.com/feed/rss", "food"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "bonappetit",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="bonappetit",
        author_fallback="Bon Appétit",
        enrich_cap=15,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking'),
    )
