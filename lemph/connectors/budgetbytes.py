"""Budget Bytes connector — Affordable, easy recipes with step-by-step photos and meal plans from Budget Bytes."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.budgetbytes.com/feed/', 'food'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "budgetbytes",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="budgetbytes",
        author_fallback='Budget Bytes',
        enrich_cap=10,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('food', 'recipes', 'cooking', 'budget'),
    )
