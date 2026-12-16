"""Slickdeals connector — frontpage shopping deals RSS feed with prices and product images."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://slickdeals.net/newsearch.php?mode=frontpage&searcharea=deals&searchin=first&rss=1", "deals"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "slickdeals",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="slickdeals",
        author_fallback="Slickdeals",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=("deals", "shopping"),
    )
