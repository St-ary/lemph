"""Architectural Digest connector — Interior design, architecture, decorating ideas, celebrity homes, and shopping from Architectural Digest."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.architecturaldigest.com/feed/rss', 'home'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "architecturaldigest",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="architecturaldigest",
        author_fallback='Architectural Digest',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('home', 'design', 'decorating'),
    )
