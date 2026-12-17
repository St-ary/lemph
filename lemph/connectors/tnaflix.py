"""TNAFlix connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "TNAFlix"
SEARCH_URL = "https://www.tnaflix.com/search"
ITEM_SPLIT = re.compile(r'(?=<div data-vid="\d+")')


def _text(raw: str) -> str:
    return util.clean_inline(re.sub(r"<[^>]+>", " ", raw or ""), 160)


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_SPLIT.split(html_text):
        vid_match = re.match(r'<div data-vid="(\d+)"', chunk)
        if not vid_match:
            continue
        link_match = re.search(r'href="(https://www\.tnaflix\.com/[^"]+/video\d+)"', chunk)
        if not link_match:
            continue
        title_match = re.search(r'class="video-title[^"]*"[^>]*>(.*?)</a>', chunk, re.S) or re.search(
            r'<img[^>]+alt="([^"]+)"', chunk, re.S
        )
        if not title_match:
            continue
        thumb_match = re.search(r'<img[^>]+src="(https?://[^"]+)"', chunk, re.S)
        duration_match = re.search(r'class="[^"]*video-duration[^"]*"[^>]*>([^<]+)</div>', chunk)
        author_match = re.search(r'href="https://www\.tnaflix\.com/profile/[^"]+"[^>]*>(.*?)</a>', chunk, re.S)
        views_match = re.search(r'icon-eye"></i>\s*([\d.,]+[KMB]?)', chunk)
        rating_match = re.search(r'icon-thumb-up"></i>\s*([\d.,]+)\s*%', chunk)
        rating = None
        if rating_match:
            try:
                rating = float(rating_match.group(1).replace(",", ".")) / 10.0
            except ValueError:
                rating = None
        title = _text(title_match.group(1)) if "video-title" in title_match.group(0)[:200] or "<" in title_match.group(1) else title_match.group(1)
        record = _nsfw.video_record(
            "tnaflix",
            vid_match.group(1),
            title,
            link_match.group(1),
            site=SITE,
            query=query,
            author=_text(author_match.group(1)) if author_match else "TNAFlix",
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
            url = http.with_query(SEARCH_URL, {"what": query})
            html_text = http.get_text(
                url,
                timeout=30,
                retries=1,
                ua=http.BROWSER_UA,
                accept="text/html,application/xhtml+xml,*/*",
                max_bytes=2_500_000,
            )
            result.records.extend(_parse(html_text, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
