"""Openverse connector — openly licensed images from Creative Commons search."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://api.openverse.org/v1/images/"
QUERIES = [
    "nature", "landscape", "city", "space", "animals", "architecture",
    "travel", "food", "flowers", "ocean", "mountains", "technology",
    "art", "pattern", "sunset", "forest", "coffee", "books", "music", "sports",
]
QUICK_QUERIES = QUERIES[:2]


def _record(item: dict, query: str) -> dict | None:
    if not isinstance(item, dict):
        return None
    image_id = str(item.get("id") or "").strip()
    title = util.clean_inline(str(item.get("title") or ""), 240) or f"{query.title()} image"
    full = str(item.get("url") or "").strip()
    thumb = str(item.get("thumbnail") or full).strip()
    if not image_id or not thumb.startswith(("http://", "https://")):
        return None
    creator = util.clean_inline(str(item.get("creator") or ""), 160) or "Openverse contributor"
    source = util.clean_inline(str(item.get("source") or "openverse"), 80)
    license_name = util.clean_inline(str(item.get("license") or "open license"), 80)
    landing = str(item.get("foreign_landing_url") or item.get("detail_url") or full).strip()
    if not landing.startswith(("http://", "https://")):
        landing = full
    description = util.clean_plain(str(item.get("description") or ""), max_chars=1500, unescape=True)
    summary = util.first_meaningful_paragraph(description, 340) or f"Openverse image by {creator} ({source}, {license_name})."
    text_bits = [description] if description else []
    text_bits.append(f"Creator: {creator}\nSource: {source}\nLicense: {license_name}")
    raw_tags = item.get("tags")
    tags: list[str] = []
    if isinstance(raw_tags, list):
        for tag in raw_tags:
            if isinstance(tag, dict):
                name = util.clean_inline(str(tag.get("name") or ""), 40)
            else:
                name = util.clean_inline(str(tag or ""), 40)
            if name and name not in tags:
                tags.append(name)
            if len(tags) >= 6:
                break
    meta = {
        "thumbnail": thumb[:900],
        "image": (full or thumb)[:900],
        "width": int(item.get("width") or 0),
        "height": int(item.get("height") or 0),
        "license": license_name,
        "creator": creator,
        "source": source,
        "landingUrl": landing,
        "site": "openverse.org",
    }
    return make_record(
        "openverse",
        image_id,
        title,
        landing,
        summary=summary,
        text="\n\n".join(text_bits),
        author=creator,
        tags=[query, source, *tags[:4], "image", "openverse"],
        meta=meta,
    )


def _fetch_query(query: str) -> list[dict]:
    data = http.get_json(
        http.with_query(API, {"q": query, "page_size": "20", "page": "1"}),
        timeout=28,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    out: list[dict] = []
    for item in (data.get("results") or []) if isinstance(data, dict) else []:
        record = _record(item, query)
        if record:
            out.append(record)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    queries = QUICK_QUERIES if quick else QUERIES
    batches, errors = safe_parallel(queries, _fetch_query, workers=2)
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
        raise RuntimeError("Openverse returned no images.")
    return result
