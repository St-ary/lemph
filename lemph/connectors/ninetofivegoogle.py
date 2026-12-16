"""9to5Google connector — Google and Android news RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://9to5google.com/feed/", "google"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "ninetofivegoogle",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="9to5google",
        author_fallback="9to5Google",
        enrich_cap=25,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'android', 'tech'),
    )
