"""Mashable connector — Digital culture, technology, entertainment, science, and trending news from Mashable."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://mashable.com/feeds/rss/all', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "mashable",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="mashable",
        author_fallback='Mashable',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'culture', 'entertainment'),
    )
