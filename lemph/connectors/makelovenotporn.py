"""MakeLoveNotPorn connector — curated real-world videos."""

from __future__ import annotations

import re

from .. import http, util
from . import _nsfw
from .base import ConnectorResult, safe_parallel

SITE = "MakeLoveNotPorn"
SITEMAP_URL = "https://makelovenotporn.tv/sitemaps/videos.xml"


def _meta(html_text: str, name: str) -> str:
    patterns = [
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(name)}["\'][^>]+content=["\']([^"\']*)["\']',
        rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{re.escape(name)}["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, html_text, re.I | re.S)
        if match:
            return util.clean_plain(match.group(1), max_chars=600)
    return ""


def _parse_page(html_text: str, url: str, lastmod: str) -> dict | None:
    id_match = re.search(r"/videos/(\d+)", url)
    if not id_match:
        return None
    title = _meta(html_text, "og:title") or _meta(html_text, "twitter:title")
    if not title:
        title_match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I)
        title = util.clean_plain(title_match.group(1) if title_match else "", max_chars=240)
    if not title:
        return None
    description = _meta(html_text, "description") or _meta(html_text, "og:description")
    thumb_match = re.search(
        r'<img[^>]+src="(https://media\.makelovenotporn\.tv/[^"]+)"[^>]+alt="[^"]*preview',
        html_text,
        re.I | re.S,
    ) or re.search(r'<img[^>]+src="(https://media\.makelovenotporn\.tv/[^"]+)"', html_text, re.I)
    thumb = util.clean_inline(thumb_match.group(1), 900) if thumb_match else ""
    return _nsfw.video_record(
        "makelovenotporn",
        id_match.group(1),
        title,
        f"https://makelovenotporn.tv/videos/{id_match.group(1)}",
        site=SITE,
        author="MakeLoveNotPorn",
        summary=description,
        tags=["curated", "real couple"],
        published_at=lastmod,
        thumbnail=thumb,
    )


def _fetch_one(item: tuple[str, str]) -> dict | None:
    url, lastmod = item
    html_text = http.get_text(
        url,
        timeout=20,
        retries=0,
        ua=http.BROWSER_UA,
        accept="text/html,application/xhtml+xml,*/*",
        max_bytes=800_000,
    )
    return _parse_page(html_text, url, lastmod)


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SITEMAP_URL])
    errors: list[str] = []
    xml_text = http.get_text(
        SITEMAP_URL,
        timeout=35,
        retries=1,
        ua=http.BROWSER_UA,
        accept="application/xml,text/xml,*/*",
        max_bytes=1_200_000,
    )
    pairs: list[tuple[str, str]] = []
    for block in re.findall(r"<url>(.*?)</url>", xml_text, re.S):
        loc = re.search(r"<loc>\s*([^<]+?)\s*</loc>", block)
        lastmod = re.search(r"<lastmod>\s*([^<]+?)\s*</lastmod>", block)
        if loc and "/videos/" in loc.group(1):
            pairs.append((loc.group(1).strip(), lastmod.group(1).strip() if lastmod else ""))
    pairs.sort(key=lambda pair: pair[1], reverse=True)
    target = 12 if quick else _nsfw.MAX_RECORDS
    if limit is not None:
        target = min(target, max(1, int(limit)))
    candidates = pairs[: min(len(pairs), target + 10)]
    values, failures = safe_parallel(candidates, _fetch_one, workers=4)
    for record in values:
        if record:
            result.records.append(record)
            if len(result.records) >= target:
                break
    if failures:
        result.errors.extend(failures[:6])
    return _nsfw.finish(result, errors, limit=limit)
