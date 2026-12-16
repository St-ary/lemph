"""The Motley Fool connector — Investing ideas, stock market analysis, personal finance, and retirement guidance from The Motley Fool."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.fool.com/feeds/index.aspx', 'investing'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "motleyfool",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="motleyfool",
        author_fallback='The Motley Fool',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'finance', 'investing', 'money'),
    )
