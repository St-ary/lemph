"""The Atlantic connector — culture, politics, science, and world affairs RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.theatlantic.com/feed/all/", "culture"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "theatlantic",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="theatlantic",
        author_fallback="The Atlantic",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=('news', 'culture'),
    )
