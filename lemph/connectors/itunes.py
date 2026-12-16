"""Apple iTunes / App Store connector — public Search API results with artwork."""

from __future__ import annotations

import re

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://itunes.apple.com/search"

QUERIES = [
    ("ebook", "ebook", "python programming"),
    ("ebook", "ebook", "machine learning"),
    ("ebook", "ebook", "business"),
    ("software", "software", "productivity"),
    ("software", "software", "photo editor"),
    ("music", "song", "pop hits"),
    ("movie", "movie", "science fiction"),
    ("podcast", "podcast", "technology"),
]
QUICK_QUERIES = QUERIES[:4]


def _artwork(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    return re.sub(r"/\d+x\d+bb\.", "/600x600bb.", raw)


def _fetch_query(spec: tuple[str, str, str]) -> list[dict]:
    media, entity, term = spec
    params = {"term": term, "media": media, "entity": entity, "limit": "25", "country": "us", "lang": "en_us"}
    data = http.get_json(http.with_query(API, params), timeout=25, retries=2)
    results = data.get("results") if isinstance(data, dict) else []
    out: list[dict] = []
    for item in results or []:
        if not isinstance(item, dict):
            continue
        track_id = item.get("trackId") or item.get("collectionId")
        title = util.clean_plain(item.get("trackName") or item.get("collectionName") or "", max_chars=300, unescape=True)
        url = item.get("trackViewUrl") or item.get("collectionViewUrl") or ""
        if not track_id or not title or not str(url).startswith("https://"):
            continue
        author = util.clean_inline(item.get("artistName") or item.get("sellerName") or "Apple", 160)
        description = util.strip_html(item.get("description") or "", max_chars=12000)
        genres = [str(g) for g in (item.get("genres") or []) if str(g).strip()]
        kind = item.get("kind") or entity
        collection = util.clean_inline(item.get("collectionName") or "", 240)
        summary = description[:440] if description else (collection or title)
        if not description and collection and collection != title:
            description = f"{title} — {collection}"
        meta = {
            "thumbnail": _artwork(item.get("artworkUrl100") or item.get("artworkUrl60") or ""),
            "genre": item.get("primaryGenreName") or (genres[0] if genres else ""),
            "kind": kind,
            "trackId": item.get("trackId"),
            "collectionName": collection,
            "price": item.get("formattedPrice") or "",
            "averageUserRating": item.get("averageUserRating"),
            "userRatingCount": item.get("userRatingCount"),
            "site": "itunes.apple.com",
        }
        metrics = {}
        if item.get("userRatingCount") is not None:
            metrics["ratings"] = int(item.get("userRatingCount") or 0)
        if item.get("price") is not None:
            metrics["price"] = item.get("price")
        rec = make_record(
            "itunes",
            str(track_id),
            title,
            str(url).strip(),
            summary=util.clean_plain(summary, max_chars=480, unescape=False),
            text=description,
            author=author,
            published_at=item.get("releaseDate") or "",
            tags=[*genres[:5], "apple", "itunes", kind],
            metrics=metrics,
            meta=meta,
        )
        out.append(rec)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    specs = QUICK_QUERIES if quick else QUERIES
    batches, errors = safe_parallel(specs, _fetch_query, workers=4)
    for err in errors[:6]:
        result.errors.append(err[:120])
    seen: set[str] = set()
    for batch in batches:
        for record in batch or []:
            if record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            result.records.append(record)
    return result
