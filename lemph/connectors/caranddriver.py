"""Car and Driver connector — Car reviews, buying guides, automotive news, road tests, and features from Car and Driver."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.caranddriver.com/rss/all.xml', 'autos'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "caranddriver",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="caranddriver",
        author_fallback='Car and Driver',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'cars', 'auto'),
    )
