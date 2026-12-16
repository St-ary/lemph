"""Spend With Pennies connector — Easy, budget-friendly dinner recipes, slow cooker meals, and comfort food from Spend With Pennies."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.spendwithpennies.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "spendwithpennies",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="spendwithpennies",
        author_fallback='Spend With Pennies',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'budget'),
    )
