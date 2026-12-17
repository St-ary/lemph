"""Bright Desire connector — curated feminist films."""

from __future__ import annotations

import re

from .. import http, util
from . import _nsfw
from .base import ConnectorResult, safe_parallel

SITE = "Bright Desire"
INDEX_URL = "https://brightdesire.com/soft/"
_NON_FILMS = {
    "about", "faq", "members", "join", "performers-at-bright-desire",
    "the-bright-desire-showreel", "real-life-couples-porn",
    "solo-masturbation-videos-with-voiceovers", "queer-porn", "category",
    "login", "register", "account", "contact", "links", "privacy-policy",
}


def _meta(html_text: str, name: str) -> str:
    patterns = [
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(name)}["\'][^>]+content=["\']([^"\']*)["\']',
        rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{re.escape(name)}["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, html_text, re.I | re.S)
        if match:
            return util.clean_plain(match.group(1), max_chars=700)
    return ""


def _parse_page(html_text: str, slug: str) -> dict | None:
    title = _meta(html_text, "og:title") or _meta(html_text, "twitter:title")
    if not title:
        match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.S | re.I)
        title = util.clean_plain(match.group(1) if match else "", max_chars=240)
    if not title:
        return None
    description = _meta(html_text, "og:description") or _meta(html_text, "description")
    thumbnail = _meta(html_text, "og:image")
    return _nsfw.video_record(
        "brightdesire",
        slug,
        title,
        f"https://brightdesire.com/soft/{slug}/",
        site=SITE,
        author="Bright Desire",
        summary=description,
        tags=["film", "curated"],
        thumbnail=thumbnail,
    )


def _fetch_one(slug: str) -> dict | None:
    html_text = http.get_text(
        f"https://brightdesire.com/soft/{slug}/",
        timeout=20,
        retries=0,
        ua=http.BROWSER_UA,
        accept="text/html,application/xhtml+xml,*/*",
        max_bytes=700_000,
    )
    return _parse_page(html_text, slug)


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[INDEX_URL])
    errors: list[str] = []
    index_html = http.get_text(
        INDEX_URL,
        timeout=30,
        retries=1,
        ua=http.BROWSER_UA,
        accept="text/html,application/xhtml+xml,*/*",
        max_bytes=900_000,
    )
    slugs: list[str] = []
    seen: set[str] = set()
    for slug in re.findall(r'href=["\']https://brightdesire\.com/soft/([a-z0-9-]+)/["\']', index_html, re.I):
        slug = slug.strip("/").lower()
        if slug in seen or slug in _NON_FILMS:
            continue
        seen.add(slug)
        slugs.append(slug)
    target = 12 if quick else _nsfw.MAX_RECORDS
    if limit is not None:
        target = min(target, max(1, int(limit)))
    candidates = slugs[: min(len(slugs), target + 8)]
    values, failures = safe_parallel(candidates, _fetch_one, workers=4)
    for record in values:
        if record:
            result.records.append(record)
            if len(result.records) >= target:
                break
    if failures:
        result.errors.extend(failures[:6])
    return _nsfw.finish(result, errors, limit=limit)
