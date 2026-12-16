"""/Film connector — Movie and TV news, reviews, trailers, features, and genre entertainment from /Film."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.slashfilm.com/feed/', 'film'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "slashfilm",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="slashfilm",
        author_fallback='/Film',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'film', 'tv'),
    )
