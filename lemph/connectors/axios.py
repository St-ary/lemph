"""Axios connector — Concise, smart news coverage of politics, business, technology, health, and the world from Axios."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://api.axios.com/feed/', 'news'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "axios",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="axios",
        author_fallback='Axios',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world', 'politics'),
    )
