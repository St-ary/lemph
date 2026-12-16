"""Medical Xpress connector — Medical research news, condition summaries, treatments, and health science from Medical Xpress."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://medicalxpress.com/rss-feed/', 'health'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "medicalxpress",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="medicalxpress",
        author_fallback='Medical Xpress',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'health', 'medicine', 'research'),
    )
