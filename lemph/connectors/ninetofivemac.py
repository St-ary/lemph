"""9to5Mac connector — Apple news and rumors RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://9to5mac.com/feed/", "apple"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "ninetofivemac",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="9to5mac",
        author_fallback="9to5Mac",
        enrich_cap=25,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'apple', 'tech'),
    )
