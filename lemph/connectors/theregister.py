"""The Register connector — Enterprise tech, security, AI, software, systems, and offbeat IT news from The Register."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.theregister.com/headlines.atom', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "theregister",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="theregister",
        author_fallback='The Register',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'security', 'software'),
    )
