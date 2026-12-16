"""Phys.org connector — Physics, space, earth science, technology, and research news from Phys.org."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://phys.org/rss-feed/', 'science'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "physorg",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="physorg",
        author_fallback='Phys.org',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('science', 'research', 'physics', 'technology'),
    )
