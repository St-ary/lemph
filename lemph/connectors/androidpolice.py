"""Android Police connector — Android news and app coverage RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.androidpolice.com/feed/", "android"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "androidpolice",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="androidpolice",
        author_fallback="Android Police",
        enrich_cap=10,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'android', 'tech'),
    )
