"""PhoneArena connector — Smartphone news, reviews, comparisons, specs, and deals from PhoneArena."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.phonearena.com/feed', 'tech'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "phonearena",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="phonearena",
        author_fallback='PhoneArena',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'tech', 'phones'),
    )
