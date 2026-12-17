"""EPORNER connector — public video search API."""

from __future__ import annotations

import time

from .. import http
from . import _nsfw
from .base import ConnectorResult

SITE = "EPORNER"
API_URL = "https://www.eporner.com/api/v2/video/search/"


def _parse(data: dict, query: str) -> list[dict]:
    records: list[dict] = []
    for item in data.get("videos") or []:
        if not isinstance(item, dict):
            continue
        vid = str(item.get("id") or "").strip()
        title = str(item.get("title") or "").strip()
        url = str(item.get("url") or "").strip()
        if not vid or not title or not url:
            continue
        thumb = item.get("default_thumb")
        thumb_src = thumb.get("src") if isinstance(thumb, dict) else str(thumb or "")
        tags = [tag.strip() for tag in str(item.get("keywords") or "").split(",") if tag.strip()]
        rating = None
        try:
            raw_rating = float(item.get("rate") or 0)
            if 0 < raw_rating <= 10:
                rating = raw_rating
        except (TypeError, ValueError):
            rating = None
        record = _nsfw.video_record(
            "eporner",
            vid,
            title,
            url,
            site=SITE,
            query=query,
            author="EPORNER",
            views=int(item.get("views") or 0),
            rating=rating,
            duration=str(item.get("length_min") or ""),
            duration_seconds=int(item.get("length_sec") or 0),
            published_at=str(item.get("added") or ""),
            thumbnail=thumb_src,
            tags=tags,
        )
        if record:
            records.append(record)
    return records


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API_URL])
    errors: list[str] = []
    for idx, query in enumerate(_nsfw.queries(quick)):
        if idx:
            time.sleep(1.0)
        try:
            url = http.with_query(
                API_URL,
                {
                    "query": query,
                    "per_page": "40",
                    "page": "1",
                    "thumbsize": "medium",
                    "format": "json",
                },
            )
            data = http.get_json(url, timeout=30, retries=1, ua=http.BROWSER_UA)
            result.records.extend(_parse(data if isinstance(data, dict) else {}, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
