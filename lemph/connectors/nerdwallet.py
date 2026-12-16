"""NerdWallet connector — Credit cards, loans, mortgages, insurance, investing, and money advice from NerdWallet."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.nerdwallet.com/blog/feed/', 'money'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "nerdwallet",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="nerdwallet",
        author_fallback='NerdWallet',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'finance', 'personal-finance', 'money'),
    )
