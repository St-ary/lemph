"""Shared RSS/Atom feed connector for news and magazine sites."""

from __future__ import annotations

from urllib.parse import urlsplit

from .. import http, pagefetch, util
from ..normalize import make_record
from ._rss import parse_feed
from .base import ConnectorResult, safe_parallel

FEED_UA = "Mozilla/5.0 (compatible; LemphBot/1.0; +https://lemph.stary.lol)"


def _load_page(url: str) -> dict | None:
    if not pagefetch.page_candidate(url):
        return None
    page = pagefetch.fetch_page(url, timeout=12.0)
    if not page or not page.get("ok"):
        return None
    return page


def fetch_feeds(
    source: str,
    feeds: list[tuple[str, str]],
    *,
    quick: bool = False,
    quick_feed_count: int = 2,
    tag: str = "",
    author_fallback: str = "",
    base_tags: tuple[str, ...] = ("news",),
    enrich_cap: int = 35,
    quick_enrich_cap: int = 3,
    limit: int | None = None,
    ua: str = FEED_UA,
) -> ConnectorResult:
    """Fetch multiple RSS/Atom feeds, dedupe items, and enrich top articles."""
    result = ConnectorResult()
    chosen = feeds[: max(1, quick_feed_count)] if quick else feeds
    seen: set[str] = set()
    for url, section in chosen:
        if url not in result.endpoints:
            result.endpoints.append(url)
        try:
            raw = http.get_text(
                url,
                timeout=25,
                retries=1,
                max_bytes=2_600_000,
                ua=ua,
                headers={"Accept-Language": "en-US,en;q=0.9"},
                accept="application/rss+xml, application/xml, text/xml, */*",
            )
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
            categories = item.get("categories", [])
            host = urlsplit(link).netloc.lower().removeprefix("www.")
            meta = {
                "section": section,
                "thumbnail": item.get("image") or "",
                "categories": categories[:8],
                "site": host,
            }
            result.records.append(
                make_record(
                    source,
                    urlsplit(link).path or link,
                    item["title"],
                    link,
                    summary=summary,
                    text=text,
                    author=item.get("author") or author_fallback,
                    published_at=item.get("published_at") or "",
                    updated_at=item.get("updated_at") or "",
                    tags=[section, tag or source, *base_tags, *categories[:4]],
                    meta=meta,
                )
            )
    result.records.sort(key=lambda r: r.get("published_at") or "", reverse=True)
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]

    cap = quick_enrich_cap if quick else enrich_cap
    if cap > 0:
        targets: list[tuple[str, dict]] = []
        used: set[str] = set()
        for record in result.records:
            if len(targets) >= cap:
                break
            url = record.get("url") or ""
            if url in used or len(record.get("text") or "") >= 900:
                continue
            if not pagefetch.page_candidate(url):
                continue
            used.add(url)
            targets.append((url, record))
        if targets:
            pages, _errors = safe_parallel(
                [url for url, _record in targets],
                _load_page,
                workers=6,
            )
            for (_url, record), page in zip(targets, pages):
                if not page:
                    continue
                text = util.clean_plain(page.get("text") or "", max_chars=20000, unescape=False)
                if len(text) >= 200 and len(text) > len(record.get("text") or ""):
                    record["text"] = text
                if page.get("description"):
                    record["summary"] = util.clean_inline(page["description"], 460)
                meta = record.setdefault("meta", {})
                image = str(page.get("image") or "").strip()
                if not meta.get("thumbnail") and image.startswith(("http://", "https://")):
                    meta["thumbnail"] = image[:900]
                meta["pageFetched"] = True
                meta["wordCount"] = int(page.get("word_count") or len(text.split()))
    return result
