"""The Verge connector — Atom feed with full article snippets and images."""

from __future__ import annotations

from urllib.parse import urlsplit

from .. import http, util
from ..normalize import make_record
from ._rss import parse_feed
from .base import ConnectorResult

FEEDS = [
    ("https://www.theverge.com/rss/index.xml", "top"),
    ("https://www.theverge.com/rss/tech/index.xml", "tech"),
]
QUICK_FEEDS = FEEDS[:1]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult()
    feeds = QUICK_FEEDS if quick else FEEDS
    seen: set[str] = set()
    for url, section in feeds:
        if url not in result.endpoints:
            result.endpoints.append(url)
        try:
            raw = http.get_text(url, timeout=25, retries=1, max_bytes=1_200_000, ua=http.BROWSER_UA, accept="application/atom+xml, application/xml, text/xml, */*")
        except Exception as exc:
            result.errors.append(f"{section}: {str(exc)[:120]}")
            continue
        for item in parse_feed(raw, url):
            link = item["url"].split("?", 1)[0]
            if link in seen:
                continue
            seen.add(link)
            text = item.get("text") or item.get("summary") or ""
            summary = item.get("summary") or util.first_meaningful_paragraph(text, 340)
            categories = item.get("categories", [])
            meta = {
                "section": section,
                "thumbnail": item.get("image") or "",
                "categories": categories[:8],
                "site": "theverge.com",
            }
            result.records.append(make_record(
                "theverge",
                urlsplit(link).path or link,
                item["title"],
                link,
                summary=summary,
                text=text,
                author=item.get("author") or "",
                published_at=item.get("published_at") or "",
                updated_at=item.get("updated_at") or "",
                tags=[section, "theverge", "tech", "news", *categories[:5]],
                meta=meta,
            ))
    result.records.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    return result
