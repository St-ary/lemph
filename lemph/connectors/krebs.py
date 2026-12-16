"""Krebs on Security connector — Investigative cybersecurity reporting, breach analysis, and fraud coverage from Brian Krebs."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://krebsonsecurity.com/feed/', 'security'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "krebs",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="krebs",
        author_fallback='Brian Krebs',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'security', 'privacy'),
    )
