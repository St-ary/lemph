"""Literary Hub connector — Book news, fiction, poetry, criticism, interviews, and literary culture from Literary Hub."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://lithub.com/feed/', 'books'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "lithub",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="lithub",
        author_fallback='Literary Hub',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('books', 'literature', 'writing', 'culture'),
    )
