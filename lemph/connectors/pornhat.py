"""PornHat connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http
from . import _nsfw
from .base import ConnectorResult

SITE = "PornHat"
SEARCH_BASE = "https://www.pornhat.com/search/"
ITEM_SPLIT = re.compile(r'(?=<div class="item thumb-bl)')


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_SPLIT.split(html_text):
        if not chunk.startswith('<div class="item thumb-bl'):
            continue
        link_match = re.search(r'<a href="(/video/[^"]+)" title="([^"]+)"', chunk)
        if not link_match:
            continue
        path = link_match.group(1).strip("/")
        id_match = re.search(r'/videos_screenshots/\d+/(\d+)/', chunk)
        external_id = id_match.group(1) if id_match else path
        thumb_match = re.search(r'<img[^>]+data-original="(https?://[^"]+)"', chunk, re.S) or re.search(
            r'<img[^>]+src="(https?://[^"]+)"', chunk, re.S
        )
        duration_match = re.search(r'class="duration[^"]*"[^>]*>\s*([^<]+?)\s*<', chunk)
        record = _nsfw.video_record(
            "pornhat",
            external_id,
            link_match.group(2),
            "https://www.pornhat.com" + link_match.group(1),
            site=SITE,
            query=query,
            author="PornHat",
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
            url = SEARCH_BASE + http.quote(query) + "/"
            html_text = http.get_text(
                url,
                timeout=30,
                retries=1,
                ua=http.BROWSER_UA,
                accept="text/html,application/xhtml+xml,*/*",
                max_bytes=2_000_000,
            )
            result.records.extend(_parse(html_text, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
