"""Wikimedia Commons connector — freely licensed images with descriptions."""

from __future__ import annotations

import time

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://commons.wikimedia.org/w/api.php"
QUERIES = [
    "nature", "landscape", "city", "architecture", "space", "animals",
    "flowers", "food", "travel", "ocean", "mountains", "art", "coffee", "books",
]
QUICK_QUERIES = QUERIES[:2]


def _meta_value(extmetadata: dict, key: str, max_chars: int = 400) -> str:
    value = extmetadata.get(key)
    if not isinstance(value, dict):
        return ""
    return util.strip_html(str(value.get("value") or ""), max_chars=max_chars)


def _record(page: dict, query: str) -> dict | None:
    page_id = page.get("pageid")
    infos = page.get("imageinfo") or []
    info = infos[0] if infos and isinstance(infos[0], dict) else {}
    title = util.clean_inline(str(page.get("title") or "").replace("File:", "", 1), 240)
    full = str(info.get("url") or "").strip()
    thumb = str(info.get("thumburl") or full).strip()
    if not page_id or not title or not thumb.startswith(("http://", "https://")):
        return None
    ext = info.get("extmetadata") if isinstance(info.get("extmetadata"), dict) else {}
    description = _meta_value(ext, "ImageDescription", 1200)
    artist = _meta_value(ext, "Artist", 220) or "Wikimedia Commons contributor"
    license_name = _meta_value(ext, "LicenseShortName", 80) or "free license"
    credit = _meta_value(ext, "Credit", 220)
    summary = util.first_meaningful_paragraph(description, 360) or f"{title} — image from Wikimedia Commons ({license_name})."
    bits = [description or f"Image from Wikimedia Commons: {title}."]
    bits.append(f"Artist: {artist}")
    bits.append(f"License: {license_name}")
    if credit:
        bits.append(f"Credit: {credit}")
    url = str(info.get("descriptionurl") or f"https://commons.wikimedia.org/?curid={page_id}")
    meta = {
        "thumbnail": thumb[:900],
        "image": (full or thumb)[:900],
        "width": int(info.get("width") or 0),
        "height": int(info.get("height") or 0),
        "license": license_name,
        "artist": artist,
        "credit": credit,
        "pageId": page_id,
        "site": "commons.wikimedia.org",
    }
    return make_record(
        "wikimedia",
        page_id,
        title,
        url,
        summary=summary,
        text="\n\n".join(bits),
        author=artist,
        tags=[query, "image", "wikimedia commons", "commons", "media"],
        meta=meta,
    )


def _fetch_query(spec: tuple[str, int]) -> list[dict]:
    query, count = spec
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "generator": "search", "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": "6", "gsrlimit": str(min(50, count)),
        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": "640",
    }
    last_error = ""
    data = None
    for attempt in range(4):
        try:
            data = http.get_json(
                http.with_query(API, params),
                timeout=30,
                retries=1,
                ua=http.USER_AGENT,
                accept="application/json",
            )
            if isinstance(data, dict) and "query" in data:
                break
            if isinstance(data, dict) and data.get("error"):
                last_error = str((data.get("error") or {}).get("code") or "api error")
            data = None
        except Exception as exc:
            last_error = str(exc)[:120]
        if attempt < 3:
            time.sleep(1.8 + attempt)
    if not data:
        raise RuntimeError(last_error or "empty Wikimedia response")
    pages = ((data.get("query") or {}).get("pages") or []) if isinstance(data, dict) else []
    out: list[dict] = []
    for page in pages:
        if isinstance(page, dict):
            record = _record(page, query)
            if record:
                out.append(record)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    queries = QUICK_QUERIES if quick else QUERIES
    count = 15 if quick else 40
    if limit is not None:
        count = min(count, max(1, int(limit)))
    batches, errors = safe_parallel([(q, count) for q in queries], _fetch_query, workers=1)
    for err in errors[:6]:
        result.errors.append(f"image search: {err[:120]}")
    seen: set[str] = set()
    for batch in batches:
        for record in batch or []:
            if record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            result.records.append(record)
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("Wikimedia Commons returned no images.")
    return result
