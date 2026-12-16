"""The Independent connector — News, politics, world affairs, business, and lifestyle reporting from The Independent."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.independent.co.uk/news/rss', 'news'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "independent",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="independent",
        author_fallback='The Independent',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world', 'politics'),
    )
