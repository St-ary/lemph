"""NME connector — Music news, album reviews, artist interviews, live gigs, and entertainment from NME."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.nme.com/feed', 'music'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "nme",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="nme",
        author_fallback='NME',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('music', 'entertainment', 'news', 'culture'),
    )
