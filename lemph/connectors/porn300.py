"""Porn300 connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "Porn300"
SEARCH_URL = "https://www.porn300.com/search/"
ITEM_SPLIT = re.compile(r'(?=<li class="grid__item grid__item--16-9 grid__item--video-thumb")')


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_SPLIT.split(html_text):
        if not chunk.startswith('<li class="grid__item grid__item--16-9'):
            continue
        link_match = re.search(r'<a href="([^"]+)" data-video-id="(\d+)"', chunk)
        if not link_match:
            continue
        title_match = re.search(r'<h3 class="grid__item__title[^"]*">(.*?)</h3>', chunk, re.S) or re.search(
            r'<img[^>]+alt="([^"]+)"', chunk, re.S
        )
        if not title_match:
            continue
        link = link_match.group(1)
        if link.startswith("/"):
            link = "https://www.porn300.com" + link
        thumb_match = re.search(r'<img[^>]+data-src="(https?://[^"]+)"', chunk, re.S) or re.search(
            r'<img[^>]+src="(https?://[^"]+)"', chunk, re.S
        )
        duration_match = re.search(r'class="duration-video">\s*([^<]+)</span>', chunk)
        data_match = re.search(r'<ul class="grid__item__data[^"]*">(.*?)</ul>', chunk, re.S)
        data_html = data_match.group(1) if data_match else ""
        views_match = re.search(r'<li>\s*([\d.,]+[KMB]?)\s*views', data_html, re.I)
        rating_match = re.search(r'class="data__vote".*?([\d.,]+)\s*%', data_html, re.S)
        rating = None
        if rating_match:
            try:
                rating = float(rating_match.group(1).replace(",", ".")) / 10.0
            except ValueError:
                rating = None
        record = _nsfw.video_record(
            "porn300",
            link_match.group(2),
            util.clean_inline(re.sub(r"<[^>]+>", " ", title_match.group(1)), 240),
            link,
            site=SITE,
            query=query,
            author="Porn300",
            views=util.parse_compact_number(views_match.group(1)) if views_match else 0,
            rating=rating,
            duration=duration_match.group(1) if duration_match else "",
            thumbnail=thumb_match.group(1) if thumb_match else "",
        )
        if record:
            records.append(record)
    return records


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SEARCH_URL])
    errors: list[str] = []
    for idx, query in enumerate(_nsfw.queries(quick)):
        if idx:
            time.sleep(1.2)
        try:
            url = http.with_query(SEARCH_URL, {"q": query})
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
