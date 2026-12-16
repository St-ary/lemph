"""ZDNET connector — Technology news, product reviews, business IT, and practical advice from ZDNET."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.zdnet.com/news/rss.xml', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "zdnet",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="zdnet",
        author_fallback='ZDNET',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'reviews'),
    )
