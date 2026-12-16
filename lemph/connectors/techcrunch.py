"""TechCrunch connector — startup, AI, security, and app news feeds."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://techcrunch.com/feed/", "top"),
    ("https://techcrunch.com/category/artificial-intelligence/feed/", "ai"),
    ("https://techcrunch.com/category/startups/feed/", "startups"),
    ("https://techcrunch.com/category/security/feed/", "security"),
    ("https://techcrunch.com/category/apps/feed/", "apps"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "techcrunch",
        FEEDS,
        quick=quick,
        quick_feed_count=2,
        tag="techcrunch",
        author_fallback="TechCrunch",
        enrich_cap=45,
        quick_enrich_cap=3,
        limit=limit,
    )
