"""Fox News connector — Breaking news, politics, business, health, and sports coverage from Fox News."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://moxie.foxnews.com/google-publisher/latest.xml', 'news'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "foxnews",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="foxnews",
        author_fallback='Fox News',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world'),
    )
