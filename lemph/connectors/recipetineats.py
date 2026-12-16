"""RecipeTin Eats connector — Easy dinner recipes, family meals, and reliable home cooking from RecipeTin Eats."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.recipetineats.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "recipetineats",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="recipetineats",
        author_fallback='RecipeTin Eats',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'dinner'),
    )
