"""Windows Central connector — Windows 11, PC hardware, Xbox, and Microsoft news, reviews, and guides from Windows Central."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.windowscentral.com/feed', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "windowscentral",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="windowscentral",
        author_fallback='Windows Central',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'windows'),
    )
