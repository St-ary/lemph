"""Nintendo Everything connector — Nintendo Switch news, reviews, guides, release dates, and rumors from Nintendo Everything."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://nintendoeverything.com/feed/', 'games'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "nintendoeverything",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="nintendoeverything",
        author_fallback='Nintendo Everything',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('games', 'news', 'nintendo'),
    )
