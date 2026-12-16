"""MakeUseOf connector — Practical tech guides, how-tos, app recommendations, and explainers from MakeUseOf."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.makeuseof.com/feed/', 'howto'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "makeuseof",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="makeuseof",
        author_fallback='MakeUseOf',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'howto', 'guides'),
    )
