"""Steam store connector — games with descriptions, genres, prices, and artwork."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

SEARCH_API = "https://store.steampowered.com/api/storesearch/"
DETAILS_API = "https://store.steampowered.com/api/appdetails"
STORE_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
QUERIES = [
    "action", "adventure", "rpg", "strategy", "indie", "simulation",
    "racing", "sports", "horror", "puzzle", "platformer", "shooter",
    "open world", "co-op", "mmo", "city builder", "survival",
    "roguelike", "metroidvania", "visual novel",
]
QUICK_QUERIES = QUERIES[:4]


def _search(term: str) -> list[dict]:
    data = http.get_json(
        http.with_query(SEARCH_API, {"term": term, "cc": "us", "l": "en"}),
        timeout=25,
        retries=1,
        ua=STORE_UA,
        accept="application/json",
    )
    items = data.get("items") if isinstance(data, dict) else []
    out = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") != "app" or not item.get("id"):
            continue
        out.append({**item, "_query": term})
    return out


def _details(app_id: str) -> dict | None:
    try:
        data = http.get_json(
            http.with_query(DETAILS_API, {"appids": app_id, "cc": "us", "l": "en"}),
            timeout=25,
            retries=1,
            ua=STORE_UA,
            accept="application/json",
        )
    except Exception:
        return None
    pack = data.get(str(app_id)) if isinstance(data, dict) else None
    if not isinstance(pack, dict) or not pack.get("success"):
        return None
    details = pack.get("data")
    return details if isinstance(details, dict) else None


def _record(app_id: str, details: dict, search_item: dict) -> dict | None:
    name = util.clean_plain(
        details.get("name") or search_item.get("name") or "",
        max_chars=240,
        unescape=True,
    )
    if not name:
        return None
    short = util.clean_plain(details.get("short_description") or "", max_chars=460, unescape=True)
    description = util.strip_html(
        details.get("detailed_description") or details.get("short_description") or "",
        max_chars=14000,
    )
    if not short:
        short = util.first_meaningful_paragraph(description, 340) or f"{name} on Steam."
    developers = [str(x) for x in (details.get("developers") or []) if str(x).strip()][:6]
    publishers = [str(x) for x in (details.get("publishers") or []) if str(x).strip()][:6]
    genres = [
        str(g.get("description") or "")
        for g in (details.get("genres") or [])
        if isinstance(g, dict) and g.get("description")
    ]
    release = details.get("release_date") if isinstance(details.get("release_date"), dict) else {}
    release_date = util.clean_inline(release.get("date") or "", 60)
    price = details.get("price_overview") if isinstance(details.get("price_overview"), dict) else {}
    price_text = util.clean_inline(price.get("final_formatted") or ("Free" if details.get("is_free") else ""), 40)
    platforms = details.get("platforms") if isinstance(details.get("platforms"), dict) else {}
    platform_names = [label for key, label in (("windows", "Windows"), ("mac", "macOS"), ("linux", "Linux")) if platforms.get(key)]
    header_image = str(details.get("header_image") or search_item.get("tiny_image") or "").strip()
    screenshots = [
        str(shot.get("path_full") or "")
        for shot in (details.get("screenshots") or [])
        if isinstance(shot, dict) and shot.get("path_full")
    ][:4]
    metacritic_raw = (details.get("metacritic") or {}).get("score") if isinstance(details.get("metacritic"), dict) else search_item.get("metascore")
    try:
        metacritic = int(metacritic_raw) if metacritic_raw not in (None, "") else 0
    except (TypeError, ValueError):
        metacritic = 0
    recommendations_raw = (details.get("recommendations") or {}).get("total") if isinstance(details.get("recommendations"), dict) else None
    try:
        recommendations = int(recommendations_raw) if recommendations_raw is not None else 0
    except (TypeError, ValueError):
        recommendations = 0

    lines = []
    if release_date:
        lines.append(f"Release date: {release_date}")
    if developers:
        lines.append("Developer: " + ", ".join(developers))
    if publishers:
        lines.append("Publisher: " + ", ".join(publishers))
    if genres:
        lines.append("Genres: " + ", ".join(genres))
    if platform_names:
        lines.append("Platforms: " + ", ".join(platform_names))
    if price_text:
        lines.append(f"Price: {price_text}")
    if metacritic:
        lines.append(f"Metacritic: {metacritic}/100")
    text_bits = [description or short]
    if lines:
        text_bits.append("\n".join(lines))
    tags = [*genres[:6], "steam", "game", *platform_names]
    metrics: dict[str, object] = {}
    if metacritic:
        metrics["metascore"] = metacritic
    if recommendations:
        metrics["recommendations"] = recommendations
    meta = {
        "thumbnail": header_image,
        "headerImage": header_image,
        "screenshots": screenshots,
        "price": price_text,
        "releaseDate": release_date,
        "developers": developers,
        "publishers": publishers,
        "platforms": platform_names,
        "genres": genres[:8],
        "isFree": bool(details.get("is_free")),
        "metacritic": metacritic or None,
        "site": "store.steampowered.com",
    }
    return make_record(
        "steam",
        app_id,
        name,
        f"https://store.steampowered.com/app/{app_id}/",
        summary=short,
        text="\n\n".join(text_bits),
        author=", ".join(developers[:2]) or "Steam",
        tags=tags,
        metrics=metrics,
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SEARCH_API, DETAILS_API])
    terms = QUICK_QUERIES if quick else QUERIES
    if limit is not None:
        terms = QUERIES[: max(1, min(len(QUERIES), int(limit)))]
    batches, errors = safe_parallel(terms, _search, workers=5)
    for err in errors[:6]:
        result.errors.append(f"search: {err[:110]}")
    by_id: dict[str, dict] = {}
    for batch in batches:
        for item in batch or []:
            by_id.setdefault(str(item["id"]), item)
    ids = list(by_id.keys())
    if quick:
        ids = ids[:12]
    if limit is not None:
        ids = ids[: max(0, int(limit))]
    if not ids:
        raise RuntimeError("Steam search returned no games.")
    details_list, detail_errors = safe_parallel(ids, _details, workers=5)
    for err in detail_errors[:4]:
        result.errors.append(f"details: {err[:110]}")
    for app_id, details in zip(ids, details_list):
        record = _record(app_id, details or {}, by_id.get(app_id) or {})
        if record:
            result.records.append(record)
    if not result.records:
        raise RuntimeError("Steam returned no game details.")
    return result
