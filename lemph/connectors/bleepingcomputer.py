"""BleepingComputer connector — Cybersecurity news, malware alerts, vulnerability coverage, and technology security analysis from BleepingComputer."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ('https://www.bleepingcomputer.com/feed/', 'security'),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "bleepingcomputer",
        FEEDS,
        quick=quick,
        quick_feed_count=1,
        tag="bleepingcomputer",
        author_fallback='BleepingComputer',
        enrich_cap=5,
        quick_enrich_cap=1,
        limit=limit,
        base_tags=('news', 'security', 'tech'),
    )
