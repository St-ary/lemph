"""Family Handyman connector — DIY projects, home improvement guides, repairs, tools, and gardening tips from Family Handyman."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.familyhandyman.com/feed/', 'home'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "familyhandyman",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="familyhandyman",
        author_fallback='Family Handyman',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('home', 'diy', 'home-improvement', 'tools'),
    )
