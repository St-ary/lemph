"""Xozilla connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "Xozilla"
SEARCH_BASE = "https://www.xozilla.com/search/"
ITEM_SPLIT = re.compile(r'(?=<a href="https://www\.xozilla\.com/videos/\d+/[^"]+/" class="item)')


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_SPLIT.split(html_text):
        if not chunk.startswith('<a href="https://www.xozilla.com/videos/'):
            continue
        link_match = re.match(r'<a href="(https://www\.xozilla\.com/videos/(\d+)/[^"]+/)"', chunk)
        if not link_match:
            continue
        title_match = re.search(r'<strong class="title">(.*?)</strong>', chunk, re.S) or re.search(
            r'<img[^>]+alt="([^"]+)"', chunk, re.S
        )
        if not title_match:
            continue
        thumb_match = re.search(r'<img[^>]+data-original="([^"]+)"', chunk, re.S) or re.search(
            r'<img[^>]+thumb="([^"]+)"', chunk, re.S
        )
        duration_match = re.search(r'<div class="duration">\s*([^<]+?)\s*</div>', chunk)
        title = util.clean_inline(re.sub(r"<[^>]+>", " ", title_match.group(1)), 240)
        record = _nsfw.video_record(
            "xozilla",
            link_match.group(2),
            title,
            link_match.group(1),
            site=SITE,
            query=query,
            author="Xozilla",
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
