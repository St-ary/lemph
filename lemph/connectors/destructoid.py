"""Destructoid connector — Video game news, reviews, features, guides, and entertainment coverage from Destructoid."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.destructoid.com/feed/', 'games'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "destructoid",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="destructoid",
        author_fallback='Destructoid',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('games', 'news', 'reviews'),
    )
