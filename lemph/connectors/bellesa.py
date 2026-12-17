"""Bellesa connector — curated adult videos from Bellesa."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .. import http
from . import _nsfw
from .base import ConnectorResult

SITE = "Bellesa"
SITEMAP_URL = "https://www.bellesa.co/sitemap-videos.xml"
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
VIDEO = "{http://www.google.com/schemas/sitemap-video/1.1}"


def _target(quick: bool, limit: int | None) -> int:
    cap = 16 if quick else _nsfw.MAX_RECORDS
    if limit is not None:
        cap = min(cap, max(1, int(limit)))
    return max(1, cap)


def _parse(xml_text: str, quick: bool, limit: int | None) -> list[dict]:
    root = ET.fromstring(xml_text)
    entries: list[dict] = []
    for node in root.findall(SM + "url"):
        loc = (node.findtext(SM + "loc") or "").strip()
        video = node.find(VIDEO + "video")
        if not loc or video is None:
            continue
        id_match = re.search(r"/videos/(\d+)", loc)
        title = (video.findtext(VIDEO + "title") or "").strip()
        if not id_match or not title:
            continue
        entries.append({
            "id": id_match.group(1),
            "url": loc,
            "title": title,
            "summary": (video.findtext(VIDEO + "description") or "").strip(),
            "thumbnail": (video.findtext(VIDEO + "thumbnail_loc") or "").strip(),
            "duration": (video.findtext(VIDEO + "duration") or "").strip(),
            "views": (video.findtext(VIDEO + "view_count") or "").strip(),
        })
    entries.sort(key=lambda item: int(item["id"]), reverse=True)
    target = _target(quick, limit)
    records: list[dict] = []
    for item in entries:
        try:
            duration_seconds = int(float(item["duration"] or 0))
        except (TypeError, ValueError):
            duration_seconds = 0
        try:
            views = int(float(item["views"] or 0))
        except (TypeError, ValueError):
            views = 0
        record = _nsfw.video_record(
            "bellesa",
            item["id"],
            item["title"],
            item["url"],
            site=SITE,
            author="Bellesa",
            summary=item["summary"],
            tags=["film", "curated"],
            views=views,
            duration_seconds=duration_seconds,
            thumbnail=item["thumbnail"],
        )
        if record:
            records.append(record)
            if len(records) >= target:
                break
    return records


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SITEMAP_URL])
    try:
        xml_text = http.get_text(
            SITEMAP_URL,
            timeout=45,
            retries=1,
            ua=http.BROWSER_UA,
            accept="application/xml,text/xml,*/*",
            max_bytes=7_000_000,
        )
        result.records.extend(_parse(xml_text, quick, limit))
    except Exception as exc:
        result.errors.append(str(exc)[:160])
    return _nsfw.finish(result, [], limit=limit)
