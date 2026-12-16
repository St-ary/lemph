"""Epicurious connector — Recipes, cooking techniques, ingredients, and kitchen advice from Epicurious."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.epicurious.com/feed/rss', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "epicurious",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="epicurious",
        author_fallback='Epicurious',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking'),
    )
