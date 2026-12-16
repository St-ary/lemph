"""Country Living connector — Country home decorating, gardening, recipes, crafts, and rural lifestyle ideas from Country Living."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.countryliving.com/rss/all.xml/', 'home'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "countryliving",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="countryliving",
        author_fallback='Country Living',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('home', 'garden', 'decorating', 'recipes'),
    )
