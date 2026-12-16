"""Smitten Kitchen connector — Approachable recipes, baking projects, and home-cooking favorites from Smitten Kitchen."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://smittenkitchen.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "smittenkitchen",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="smittenkitchen",
        author_fallback='Smitten Kitchen',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'baking'),
    )
