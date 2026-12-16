"""Newsweek connector — World, politics, technology, health, and culture reporting from Newsweek."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.newsweek.com/rss', 'news'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "newsweek",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="newsweek",
        author_fallback='Newsweek',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world'),
    )
