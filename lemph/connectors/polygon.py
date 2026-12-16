"""Polygon connector — video game and entertainment news Atom feed with article pages."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.polygon.com/rss/index.xml", "gaming"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "polygon",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="polygon",
        author_fallback="Polygon",
        enrich_cap=10,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=("gaming", "games"),
    )
