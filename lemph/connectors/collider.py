"""Collider connector — film and television news RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://collider.com/feed/", "film"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "collider",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="collider",
        author_fallback="Collider",
        enrich_cap=8,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('movies', 'tv', 'entertainment'),
    )
