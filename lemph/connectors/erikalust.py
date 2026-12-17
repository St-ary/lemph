"""Erika Lust connector — curated indie adult films."""

from __future__ import annotations

import re
import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "Erika Lust"
SITEMAPS = ["https://erikalust.com/generic1.xml.gz", "https://erikalust.com/generic2.xml.gz"]


def _target(quick: bool, limit: int | None) -> int:
    cap = 16 if quick else _nsfw.MAX_RECORDS
    if limit is not None:
        cap = min(cap, max(1, int(limit)))
    return max(1, cap)


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=list(SITEMAPS[:1] if quick else SITEMAPS))
    errors: list[str] = []
    slugs: list[str] = []
    seen: set[str] = set()
    for idx, sitemap in enumerate(SITEMAPS[:1] if quick else SITEMAPS):
        if idx:
            time.sleep(0.8)
        try:
            xml_text = http.get_text(
                sitemap,
                timeout=35,
                retries=1,
                ua=http.BROWSER_UA,
                accept="application/xml,text/xml,*/*",
                max_bytes=3_000_000,
            )
            for loc in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml_text):
                match = re.search(r"/film/([^/?#]+)/?$", loc)
                if not match:
                    continue
                slug = match.group(1)
                if slug in seen:
                    continue
                seen.add(slug)
                slugs.append(slug)
        except Exception as exc:
            errors.append(f"{sitemap}: {str(exc)[:120]}")
    target = _target(quick, limit)
    records: list[dict] = []
    for slug in slugs:
        title = _nsfw.slug_title(slug)
        record = _nsfw.video_record(
            "erikalust",
            slug,
            title,
            f"https://erikalust.com/film/{slug}",
            site=SITE,
            author="Erika Lust",
            tags=["film", "curated"],
        )
        if record:
            records.append(record)
            if len(records) >= target:
                break
    result.records.extend(records)
    return _nsfw.finish(result, errors, limit=limit)
