"""New Scientist connector — Science news, discoveries, space, health, technology, and environment reporting from New Scientist."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.newscientist.com/feed/home/', 'science'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "newscientist",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="newscientist",
        author_fallback='New Scientist',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'science', 'technology', 'space'),
    )
