"""Medium connector — popular tag RSS feeds with readable article text."""

from __future__ import annotations

from urllib.parse import urlsplit

from .. import http, util
from ..normalize import make_record
from ._rss import parse_feed
from .base import ConnectorResult

TAGS = [
    "programming", "technology", "artificial-intelligence", "web-development",
    "data-science", "cybersecurity", "startups", "design",
]
QUICK_TAGS = ["programming", "technology", "artificial-intelligence", "web-development"]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult()
    tags = QUICK_TAGS if quick else TAGS
    seen: set[str] = set()
    for tag in tags:
        url = f"https://medium.com/feed/tag/{tag}"
        if url not in result.endpoints:
            result.endpoints.append(url)
        try:
            raw = http.get_text(url, timeout=25, retries=1, max_bytes=900_000, ua=http.BROWSER_UA, accept="application/rss+xml, application/xml, text/xml, */*")
        except Exception as exc:
            result.errors.append(f"#{tag}: {str(exc)[:120]}")
            continue
        for item in parse_feed(raw, url):
            link = item["url"]
            if link in seen:
                continue
            seen.add(link)
            text = item.get("text") or item.get("summary") or ""
            summary = item.get("summary") or util.first_meaningful_paragraph(text, 340)
            categories = [c for c in item.get("categories", []) if c.lower() not in ("medium",)]
            path = urlsplit(link).path or link
            meta = {
                "feedTag": tag,
                "thumbnail": item.get("image") or "",
                "categories": categories[:8],
                "site": "medium.com",
            }
            result.records.append(make_record(
                "medium",
                path,
                item["title"],
                link,
                summary=summary,
                text=text,
                author=item.get("author") or "",
                published_at=item.get("published_at") or "",
                tags=[tag, *categories[:6], "medium", "article"],
                meta=meta,
            ))
    result.records.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    return result
