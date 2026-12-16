"""ScienceDaily Health connector — Health and medical science news, research summaries, and wellness studies from ScienceDaily."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.sciencedaily.com/rss/health_medicine.xml', 'health'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "sciencedaily",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="sciencedaily",
        author_fallback='ScienceDaily',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'health', 'science', 'research'),
    )
