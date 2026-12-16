"""Smithsonian Magazine connector — History, science, nature, archaeology, art, and culture stories from Smithsonian Magazine."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.smithsonianmag.com/rss/latest_articles/', 'history'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "smithsonianmag",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="smithsonianmag",
        author_fallback='Smithsonian Magazine',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('history', 'science', 'culture', 'art'),
    )
