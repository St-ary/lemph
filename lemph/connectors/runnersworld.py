"""Runner's World connector — Running advice, training plans, shoe reviews, race coverage, and fitness guidance from Runner’s World."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.runnersworld.com/rss/all.xml', 'running'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "runnersworld",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="runnersworld",
        author_fallback="Runner's World",
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('sports', 'fitness', 'running', 'health'),
    )
