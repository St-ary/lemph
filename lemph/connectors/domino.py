"""Domino connector — Home design, decorating ideas, shopping, renovations, and lifestyle inspiration from Domino."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.domino.com/feed/', 'home'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "domino",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="domino",
        author_fallback='Domino',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('home', 'design', 'decorating'),
    )
