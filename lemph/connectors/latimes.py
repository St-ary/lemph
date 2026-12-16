"""Los Angeles Times connector — California, U.S., and world news, business, entertainment, and culture from the Los Angeles Times."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.latimes.com/rss2.0.xml', 'news'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "latimes",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="latimes",
        author_fallback='Los Angeles Times',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'us', 'california'),
    )
