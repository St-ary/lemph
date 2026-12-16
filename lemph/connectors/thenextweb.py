"""TNW connector — Technology, startups, programming, and digital culture news from TNW."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://thenextweb.com/feed', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "thenextweb",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="thenextweb",
        author_fallback='TNW',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'startups'),
    )
