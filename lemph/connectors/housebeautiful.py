"""House Beautiful connector — Interior design inspiration, decorating ideas, room makeovers, and home shopping from House Beautiful."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.housebeautiful.com/rss/all.xml/', 'home'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "housebeautiful",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="housebeautiful",
        author_fallback='House Beautiful',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('home', 'design', 'decorating'),
    )
