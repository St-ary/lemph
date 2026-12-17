"""Lustery connector — curated real-couple films."""

from __future__ import annotations

import json
import re

from .. import http
from . import _nsfw
from .base import ConnectorResult, safe_parallel

SITE = "Lustery"
SITEMAP_URL = "https://lustery.com/sitemap.xml"


def _find_video_object(value):
    if isinstance(value, dict):
        if value.get("@type") == "VideoObject":
            return value
        for child in value.values():
            found = _find_video_object(child)
            if found:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _find_video_object(child)
            if found:
                return found
    return None


def _first(value) -> str:
    if isinstance(value, list):
        return str(value[0]) if value else ""
    return str(value or "")


def _parse_page(html_text: str, url: str) -> dict | None:
    video: dict | None = None
    for raw in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html_text, re.S | re.I):
        try:
            data = json.loads(raw.strip())
        except Exception:
            continue
        video = _find_video_object(data)
        if video:
            break
    if not video:
        return None
    name = str(video.get("name") or "").strip()
    slug_match = re.search(r"/video/([^/?#]+)", url)
    slug = slug_match.group(1) if slug_match else ""
    if not name or not slug:
        return None
    keywords = video.get("keywords") or []
    if isinstance(keywords, str):
        keywords = [part.strip() for part in keywords.split(",") if part.strip()]
    genre = video.get("genre") or []
    if isinstance(genre, str):
        genre = [genre]
    tags = [str(item) for item in list(genre or []) + list(keywords or [])][:10]
    return _nsfw.video_record(
        "lustery",
        slug,
        name,
        f"https://lustery.com/video/{slug}",
        site=SITE,
        author="Lustery",
        summary=str(video.get("description") or ""),
        tags=tags,
        duration_seconds=_nsfw.parse_iso_duration(video.get("duration")),
        published_at=str(video.get("uploadDate") or ""),
        thumbnail=_first(video.get("thumbnailUrl")),
    )


def _fetch_one(url: str) -> dict | None:
    html_text = http.get_text(
        url,
        timeout=20,
        retries=0,
        ua=http.BROWSER_UA,
        accept="text/html,application/xhtml+xml,*/*",
        max_bytes=800_000,
    )
    return _parse_page(html_text, url)


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SITEMAP_URL])
    errors: list[str] = []
    xml_text = http.get_text(
        SITEMAP_URL,
        timeout=35,
        retries=1,
        ua=http.BROWSER_UA,
        accept="application/xml,text/xml,*/*",
        max_bytes=900_000,
    )
    urls = []
    seen: set[str] = set()
    for loc in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml_text):
        loc = loc.strip()
        if "/video/" not in loc or loc in seen:
            continue
        seen.add(loc)
        urls.append(loc)
    target = 12 if quick else _nsfw.MAX_RECORDS
    if limit is not None:
        target = min(target, max(1, int(limit)))
    candidates = urls[: min(len(urls), target + 10)]
    values, failures = safe_parallel(candidates, _fetch_one, workers=4)
    for record in values:
        if record:
            result.records.append(record)
            if len(result.records) >= target:
                break
    if failures:
        result.errors.extend(failures[:6])
    return _nsfw.finish(result, errors, limit=limit)
