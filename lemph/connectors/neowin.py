"""Neowin connector — Microsoft, Windows, software, gaming, and technology news from Neowin."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.neowin.net/news/rss/', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "neowin",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="neowin",
        author_fallback='Neowin',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'microsoft'),
    )
