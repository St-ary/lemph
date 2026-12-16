"""Deutsche Welle connector — German and international news, politics, business, science, and culture from Deutsche Welle."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://rss.dw.com/rdf/rss-en-all', 'world'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "dw",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="dw",
        author_fallback='Deutsche Welle',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'world', 'europe', 'germany'),
    )
