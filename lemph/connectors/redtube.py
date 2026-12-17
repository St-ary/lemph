"""RedTube connector — public video search API."""

from __future__ import annotations

import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "RedTube"
API_URL = "https://api.redtube.com/"


def _parse(data: dict, query: str) -> list[dict]:
    records: list[dict] = []
    for item in data.get("videos") or []:
        video = item.get("video") if isinstance(item, dict) else None
        if not isinstance(video, dict):
            continue
        vid = str(video.get("video_id") or "").strip()
        title = str(video.get("title") or "").strip()
        url = str(video.get("url") or "").strip()
        if not vid or not title or not url:
            continue
        tags = []
        for tag in video.get("tags") or []:
            if isinstance(tag, dict) and tag.get("tag_name"):
                tags.append(tag["tag_name"])
        rating = None
        try:
            raw_rating = float(video.get("rating"))
            if raw_rating > 0:
                rating = raw_rating / 10.0
        except (TypeError, ValueError):
            rating = None
        record = _nsfw.video_record(
            "redtube",
            vid,
            title,
            url,
            site=SITE,
            query=query,
            author="RedTube",
            views=int(video.get("views") or 0),
            rating=rating,
            duration=str(video.get("duration") or ""),
            published_at=str(video.get("publish_date") or ""),
            thumbnail=str(video.get("thumb") or video.get("default_thumb") or ""),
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
                    "data": "redtube.Videos.searchVideos",
                    "output": "json",
                    "search": query,
                    "thumbsize": "medium",
                    "page": "1",
                },
            )
            data = http.get_json(url, timeout=30, retries=1, ua=http.BROWSER_UA)
            result.records.extend(_parse(data if isinstance(data, dict) else {}, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
