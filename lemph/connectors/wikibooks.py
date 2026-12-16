"""Wikibooks connector — open textbooks and guides from the English Wikibooks API."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://en.wikibooks.org/w/api.php"

SEEDS: list[tuple[str, str]] = [
    ("Python Programming", "programming"),
    ("JavaScript", "programming"),
    ("C Programming", "programming"),
    ("Java Programming", "programming"),
    ("Go Programming", "programming"),
    ("Rust", "programming"),
    ("HTML", "web"),
    ("CSS", "web"),
    ("Web Design", "web"),
    ("SQL", "data"),
    ("Linux", "linux"),
    ("Ubuntu", "linux"),
    ("Bash Shell Scripting", "linux"),
    ("LaTeX", "writing"),
    ("Blender 3D: Noob to Pro", "design"),
    ("GIMP", "design"),
    ("Digital Photography", "design"),
    ("Music Theory", "music"),
    ("Guitar", "music"),
    ("Piano", "music"),
    ("Calculus", "math"),
    ("Linear Algebra", "math"),
    ("Statistics", "math"),
    ("Physics", "science"),
    ("Chemistry", "science"),
    ("Biology", "science"),
    ("Astronomy", "science"),
    ("World History", "history"),
    ("US History", "history"),
    ("English Grammar", "language"),
    ("Spanish", "language"),
    ("French", "language"),
    ("Japanese", "language"),
    ("Cookbook", "food"),
    ("Healthy eating", "food"),
    ("Gardening", "lifestyle"),
    ("Woodworking", "lifestyle"),
    ("First Aid", "health"),
    ("Machine Learning", "ai"),
    ("Artificial Intelligence", "ai"),
    ("Cybersecurity", "security"),
    ("Personal Finance", "business"),
    ("Economics", "business"),
    ("Accounting", "business"),
]


def _search(seed: str, count: int) -> list[str]:
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "list": "search", "srsearch": seed, "srlimit": str(count), "srnamespace": "0",
    }
    data = http.get_json(http.with_query(API, params), timeout=30, retries=2, ua=http.USER_AGENT)
    return [item.get("title") or "" for item in (data.get("query") or {}).get("search") or [] if item.get("title")]


def _fetch_page(item: tuple[str, str]) -> dict | None:
    title, tag = item
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "titles": title, "redirects": "1",
        "prop": "extracts|info|pageimages", "inprop": "url",
        "explaintext": "1", "exlimit": "1",
        "piprop": "thumbnail", "pithumbsize": "480",
    }
    data = http.get_json(http.with_query(API, params), timeout=35, retries=2, ua=http.USER_AGENT)
    pages = (data.get("query") or {}).get("pages") or []
    if not pages:
        return None
    page = pages[0]
    extract = util.clean_plain(page.get("extract") or "", max_chars=24000, unescape=False)
    if len(extract) < 160:
        return None
    actual_title = page.get("title") or title
    url = page.get("fullurl") or ("https://en.wikibooks.org/wiki/" + http.quote(actual_title.replace(" ", "_")))
    summary = util.first_meaningful_paragraph(extract, 340) or util.truncate(extract, 340)
    thumbnail = (page.get("thumbnail") or {}).get("source") or ""
    meta = {
        "pageId": page.get("pageid"),
        "wordCount": len(extract.split()),
        "thumbnail": thumbnail,
        "section": tag,
        "site": "wikibooks.org",
    }
    return make_record(
        "wikibooks",
        page.get("pageid") or actual_title,
        actual_title,
        url,
        summary=summary,
        text=extract,
        author="Wikibooks",
        tags=[tag, "wikibooks", "textbook", "guide"],
        metrics={"words": len(extract.split())},
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    seeds = SEEDS[:10] if quick else SEEDS
    per_seed = 1 if quick else 2
    if limit is not None:
        seeds = seeds[: max(1, min(len(seeds), int(limit)))]
    titles: dict[str, str] = {}
    for seed, tag in seeds:
        try:
            for title in _search(seed, per_seed + 1)[:per_seed]:
                titles.setdefault(title, tag)
        except Exception as exc:
            result.errors.append(f"search {seed}: {str(exc)[:100]}")
    records, errors = safe_parallel(list(titles.items()), _fetch_page, workers=6)
    for err in errors[:8]:
        result.errors.append(f"page: {err[:110]}")
    for record in records:
        if record:
            result.records.append(record)
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("Wikibooks returned no pages.")
    return result
