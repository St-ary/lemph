"""Taste of Home connector — recipes, cooking tips, and food RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.tasteofhome.com/feed/", "food"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "tasteofhome",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="tasteofhome",
        author_fallback="Taste of Home",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking'),
    )
