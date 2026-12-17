"""FrolicMe connector — curated cinematic adult films."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "FrolicMe"
SITEMAP_URL = "https://www.frolicme.com/cpt_films-sitemap.xml"
SM = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
IMAGE = "{http://www.google.com/schemas/sitemap-image/1.1}"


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
        match = re.search(r"/films/([^/]+)/?$", loc)
        if not loc or not match:
            continue
        image = node.find(".//" + IMAGE + "loc")
        entries.append({
            "slug": match.group(1),
            "url": loc,
            "lastmod": (node.findtext(SM + "lastmod") or "").strip(),
            "thumbnail": (image.text or "").strip() if image is not None else "",
        })
    entries.sort(key=lambda item: item["lastmod"], reverse=True)
    target = _target(quick, limit)
    records: list[dict] = []
    for item in entries:
        title = _nsfw.slug_title(item["slug"])
        record = _nsfw.video_record(
            "frolicme",
            item["slug"],
            title,
            item["url"],
            site=SITE,
            author="FrolicMe",
            tags=["film", "curated"],
            published_at=item["lastmod"],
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
            timeout=40,
            retries=1,
            ua=http.BROWSER_UA,
            accept="application/xml,text/xml,*/*",
            max_bytes=1_000_000,
        )
        result.records.extend(_parse(xml_text, quick, limit))
    except Exception as exc:
        result.errors.append(str(exc)[:160])
    return _nsfw.finish(result, [], limit=limit)
