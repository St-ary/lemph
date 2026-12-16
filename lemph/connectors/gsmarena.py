"""GSMArena connector — Phone reviews, specifications, rumors, and mobile industry news from GSMArena."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.gsmarena.com/rss-news-reviews.php3', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "gsmarena",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="gsmarena",
        author_fallback='GSMArena',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'phones'),
    )
