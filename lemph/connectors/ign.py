"""IGN connector — Video game news, reviews, guides, movies, and TV coverage from IGN."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://feeds.ign.com/ign/all', 'games'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "ign",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="ign",
        author_fallback='IGN',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('games', 'entertainment', 'reviews'),
    )
