"""Rolling Stone connector — Music, TV and movies, culture, politics, and entertainment news from Rolling Stone."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.rollingstone.com/feed/', 'culture'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "rollingstone",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="rollingstone",
        author_fallback='Rolling Stone',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('entertainment', 'music', 'culture'),
    )
