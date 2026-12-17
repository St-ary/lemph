"""XNXX connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "XNXX"
SEARCH_BASE = "https://www.xnxx.com/search/"
ITEM_SPLIT = re.compile(r'(?=<div id="video_)')


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_SPLIT.split(html_text):
        if not chunk.startswith('<div id="video_') or "thumb-block" not in chunk[:600]:
            continue
        link_match = re.search(r'href="/video-([^/"]+)/([^"]+)"', chunk)
        if not link_match:
            continue
        eid = link_match.group(1)
        title_match = re.search(r'<p><a href="/video-[^"]+"[^>]*title="([^"]+)"', chunk, re.S) or re.search(
            r'<a[^>]+href="/video-[^"]+"[^>]*title="([^"]+)"', chunk, re.S
        )
        if not title_match:
            continue
        thumb_match = re.search(r'<img[^>]+data-src="(https?://[^"]+)"', chunk, re.S)
        meta_match = re.search(r'<p class="metadata">(.*?)</p>', chunk, re.S)
        meta_html = meta_match.group(1) if meta_match else chunk[:2500]
        duration_match = re.search(r"(\d+(?:\.\d+)?\s*min|\d{1,2}:\d{2}(?::\d{2})?)", meta_html, re.I)
        views_match = re.search(r'class="right">\s*([\d.,]+[KMB]?)', meta_html, re.S)
        author_match = re.search(r'class="name">([^<]+)</span>', chunk)
        record = _nsfw.video_record(
            "xnxx",
            eid,
            title_match.group(1),
            f"https://www.xnxx.com/video-{eid}/{link_match.group(2)}",
            site=SITE,
            query=query,
            author=author_match.group(1) if author_match else "",
            views=util.parse_compact_number(views_match.group(1)) if views_match else 0,
            duration=duration_match.group(1) if duration_match else "",
            thumbnail=thumb_match.group(1) if thumb_match else "",
        )
        if record:
            records.append(record)
    return records


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SEARCH_BASE])
    errors: list[str] = []
    for idx, query in enumerate(_nsfw.queries(quick)):
        if idx:
            time.sleep(1.2)
        try:
            url = SEARCH_BASE + http.quote(query)
            html_text = http.get_text(
                url,
                timeout=30,
                retries=1,
                ua=http.BROWSER_UA,
                accept="text/html,application/xhtml+xml,*/*",
                max_bytes=1_500_000,
            )
            result.records.extend(_parse(html_text, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
