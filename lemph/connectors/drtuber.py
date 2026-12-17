"""DrTuber connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "DrTuber"
SEARCH_BASE = "https://www.drtuber.com/search/videos/"
ITEM_SPLIT = re.compile(r'(?=<a href="/video/\d+/[^"]+" class="th ch-video)')


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_SPLIT.split(html_text):
        if not chunk.startswith('<a href="/video/'):
            continue
        link_match = re.match(r'<a href="(/video/(\d+)/[^"]+)"', chunk)
        if not link_match:
            continue
        title_match = re.search(r'<img[^>]+alt="([^"]+)"', chunk, re.S)
        if not title_match:
            continue
        thumb_match = re.search(r'<img[^>]+src="(https?://[^"]+)"', chunk, re.S)
        duration_match = re.search(r'<em class="time_thumb">\s*<em>([^<]+)</em>', chunk)
        rating_match = re.search(r'<em class="rate_thumb">.*?<em>([\d.,]+)\s*%</em>', chunk, re.S)
        rating = None
        if rating_match:
            try:
                rating = float(rating_match.group(1).replace(",", ".")) / 10.0
            except ValueError:
                rating = None
        record = _nsfw.video_record(
            "drtuber",
            link_match.group(2),
            title_match.group(1),
            "https://www.drtuber.com" + link_match.group(1),
            site=SITE,
            query=query,
            author="DrTuber",
            rating=rating,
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
