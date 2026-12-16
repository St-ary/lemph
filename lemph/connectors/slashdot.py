"""Slashdot connector — Technology news, Linux, science, programming, and IT discussion from Slashdot."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://rss.slashdot.org/Slashdot/slashdotMain', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "slashdot",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="slashdot",
        author_fallback='Slashdot',
        enrich_cap=3,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'linux', 'science'),
    )
