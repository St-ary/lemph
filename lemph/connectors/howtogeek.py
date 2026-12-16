"""How-To Geek connector — tech tips, guides, and product explainers RSS feed."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.howtogeek.com/feed/", "tech"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "howtogeek",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="howtogeek",
        author_fallback="How-To Geek",
        enrich_cap=8,
        quick_enrich_cap=2,
        limit=limit,
        base_tags=('news', 'tech'),
    )
