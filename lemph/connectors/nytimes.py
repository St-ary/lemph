"""The New York Times connector — top stories, world, tech, science, business, and sports RSS feeds."""

from __future__ import annotations

from ._feeds import fetch_feeds
from .base import ConnectorResult

FEEDS = [
    ("https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml", "top"),
    ("https://rss.nytimes.com/services/xml/rss/nyt/World.xml", "world"),
    ("https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml", "technology"),
    ("https://rss.nytimes.com/services/xml/rss/nyt/Science.xml", "science"),
    ("https://rss.nytimes.com/services/xml/rss/nyt/Business.xml", "business"),
    ("https://rss.nytimes.com/services/xml/rss/nyt/Sports.xml", "sports"),
]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    return fetch_feeds(
        "nytimes",
        FEEDS,
        quick=quick,
        quick_feed_count=2,
        tag="nytimes",
        author_fallback="The New York Times",
        enrich_cap=0,
        quick_enrich_cap=0,
        limit=limit,
        base_tags=("news",),
    )
