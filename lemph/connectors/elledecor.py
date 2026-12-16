"""ELLE Decor connector — Interior design, decorating ideas, architecture, trends, and shopping from ELLE Decor."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.elledecor.com/rss/all.xml/', 'home'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "elledecor",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="elledecor",
        author_fallback='ELLE Decor',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('home', 'design', 'decorating'),
    )
