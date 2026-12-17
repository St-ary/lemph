"""xHamster connector — mainstream adult video listings."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "xHamster"
SEARCH_BASE = "https://xhamster.com/search/"
ITEM_SPLIT = re.compile(r'(?=<div class="container-[^"]*thumb-list__item[^"]*" data-video-id="\d+")')


def _clean_fragment(value: str) -> str:
    value = re.sub(r"<!--.*?-->", " ", value or "", flags=re.S)
    return util.clean_inline(re.sub(r"<[^>]+>", " ", value), 120)


def _parse(html_text: str, query: str) -> list[dict]:
    records: list[dict] = []
    for chunk in ITEM_SPLIT.split(html_text):
        if not chunk.startswith('<div class="container-'):
            continue
        vid_match = re.search(r'data-video-id="(\d+)"', chunk[:400])
        href_match = re.search(r'href="(https://xhamster\.com/videos/[^"]+)"', chunk)
        if not vid_match or not href_match:
            continue
        title_match = re.search(
            r'class="[^"]*video-thumb-info__name[^"]*"[^>]*title="([^"]+)"', chunk, re.S
        ) or re.search(r'<img[^>]+alt="([^"]+)"', chunk, re.S)
        if not title_match:
            continue
        thumb_match = re.search(r'<img[^>]+class="[^"]*thumb-image-container__image[^"]*"[^>]*src="([^"]+)"', chunk, re.S)
        duration_match = re.search(r'data-role="video-duration".*?(\d{1,2}:\d{2}(?::\d{2})?)', chunk, re.S)
        views_match = re.search(r'class="video-thumb-views">([^<]+)<', chunk)
        uploader_match = re.search(r'class="video-uploader__name"[^>]*>(.*?)</a>', chunk, re.S)
        record = _nsfw.video_record(
            "xhamster",
            vid_match.group(1),
            title_match.group(1),
            href_match.group(1),
            site=SITE,
            query=query,
            author=_clean_fragment(uploader_match.group(1)) if uploader_match else "",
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
                max_bytes=2_500_000,
            )
            result.records.extend(_parse(html_text, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
