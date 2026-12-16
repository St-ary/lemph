"""BBC News connector — public RSS feeds across top stories and sections."""

from __future__ import annotations

from urllib.parse import urlsplit

from .. import http, util
from ..normalize import make_record
from ._rss import parse_feed
from .base import ConnectorResult

FEEDS = [
    ("https://feeds.bbci.co.uk/news/rss.xml", "top"),
    ("https://feeds.bbci.co.uk/news/technology/rss.xml", "technology"),
    ("https://feeds.bbci.co.uk/news/business/rss.xml", "business"),
    ("https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "science"),
    ("https://feeds.bbci.co.uk/news/world/rss.xml", "world"),
]
QUICK_FEEDS = FEEDS[:2]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult()
    feeds = QUICK_FEEDS if quick else FEEDS
    seen: set[str] = set()
    for url, section in feeds:
        if url not in result.endpoints:
            result.endpoints.append(url)
        try:
            raw = http.get_text(url, timeout=25, retries=1, max_bytes=800_000, ua=http.BROWSER_UA, accept="application/rss+xml, application/xml, text/xml, */*")
        except Exception as exc:
            result.errors.append(f"{section}: {str(exc)[:120]}")
            continue
        for item in parse_feed(raw, url):
            link = item["url"].split("?", 1)[0]
            if link in seen:
                continue
            seen.add(link)
            summary = item.get("summary") or ""
            text = item.get("text") or summary
            if not summary:
                summary = util.first_meaningful_paragraph(text, 340) if text else item["title"]
            path = urlsplit(link).path or link
            meta = {
                "section": section,
                "thumbnail": item.get("image") or "",
                "categories": item.get("categories", [])[:6],
                "site": "bbc.co.uk",
            }
            result.records.append(make_record(
                "bbc",
                path,
                item["title"],
                link,
                summary=summary,
                text=text,
                author=item.get("author") or "BBC News",
                published_at=item.get("published_at") or "",
                tags=[section, "bbc", "news", *item.get("categories", [])[:4]],
                meta=meta,
            ))
    result.records.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    return result
