"""Pornhub connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "Pornhub"
SEARCH_URL = "https://www.pornhub.com/video/search"
ITEM_RE = re.compile(r'<li class="pcVideoListItem[^"]*"[^>]*>.*?</li>', re.S)


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_RE.findall(html_text):
        key_match = re.search(r'data-video-vkey="([^"]+)"', chunk)
        if not key_match:
            continue
        key = key_match.group(1)
        title_match = re.search(
            r'<a[^>]+href="/view_video\.php\?viewkey=[^"]*"[^>]*\btitle="([^"]+)"', chunk, re.S
        ) or re.search(r'<img[^>]+alt="([^"]+)"', chunk, re.S)
        if not title_match:
            continue
        thumb_match = re.search(r'data-mediumthumb="([^"]+)"', chunk) or re.search(
            r'<img[^>]+src="(https?://[^"]+)"', chunk, re.S
        )
        duration_match = re.search(r'<var[^>]*class="[^"]*duration[^"]*"[^>]*>([^<]+)</var>', chunk)
        views_match = re.search(r'<span class="views">.*?<var>([^<]+)</var>', chunk, re.S)
        added_match = re.search(r'<var class="added">([^<]+)</var>', chunk)
        uploader_match = re.search(r'<div class="usernameWrap">.*?<a[^>]*>([^<]+)</a>', chunk, re.S)
        record = _nsfw.video_record(
            "pornhub",
            key,
            title_match.group(1),
            f"https://www.pornhub.com/view_video.php?viewkey={key}",
            site=SITE,
            query=query,
            author=uploader_match.group(1) if uploader_match else "",
            views=util.parse_compact_number(views_match.group(1)) if views_match else 0,
            duration=duration_match.group(1) if duration_match else "",
            published_at=util.approx_iso_from_relative(added_match.group(1)) if added_match else "",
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
            url = http.with_query(SEARCH_URL, {"search": query})
            html_text = http.get_text(
                url,
                timeout=30,
                retries=1,
                ua=http.BROWSER_UA,
                accept="text/html,application/xhtml+xml,*/*",
                max_bytes=3_500_000,
            )
            result.records.extend(_parse(html_text, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
