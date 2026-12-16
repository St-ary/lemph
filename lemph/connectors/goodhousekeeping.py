"""Good Housekeeping connector — Home advice, recipes, health, product reviews, and everyday life tips from Good Housekeeping."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.goodhousekeeping.com/rss/all.xml/', 'home'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "goodhousekeeping",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="goodhousekeeping",
        author_fallback='Good Housekeeping',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('home', 'recipes', 'health', 'reviews'),
    )
