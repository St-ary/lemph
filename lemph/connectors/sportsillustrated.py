"""Sports Illustrated connector — NFL, NBA, MLB, college, and soccer news, analysis, and features from Sports Illustrated."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.si.com/feed', 'sports'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "sportsillustrated",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="sportsillustrated",
        author_fallback='Sports Illustrated',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('sports', 'news'),
    )
