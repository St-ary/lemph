"""The Guardian connector — world, tech, science, business, food, travel, sport, culture."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://www.theguardian.com/world/rss", "world"),
    ("https://www.theguardian.com/technology/rss", "technology"),
    ("https://www.theguardian.com/science/rss", "science"),
    ("https://www.theguardian.com/business/rss", "business"),
    ("https://www.theguardian.com/food/rss", "food"),
    ("https://www.theguardian.com/travel/rss", "travel"),
    ("https://www.theguardian.com/sport/rss", "sport"),
    ("https://www.theguardian.com/culture/rss", "culture"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    # Article pages sit behind a consent wall for non-browser clients, so the
    # feed's title, standfirst, section, date, and image are used directly.
    return fetch_feeds(
        "guardian",
        FEEDS,
        quick=quick,
        quick_feed_count=3,
        tag="guardian",
        author_fallback="The Guardian",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
    )
