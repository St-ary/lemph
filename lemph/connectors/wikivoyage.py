"""Wikivoyage connector — travel guides with full plain-text extracts and images."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://en.wikivoyage.org/w/api.php"

DESTINATIONS: list[tuple[str, str]] = [
    ("Paris", "europe"), ("London", "europe"), ("Rome", "europe"),
    ("Barcelona", "europe"), ("Amsterdam", "europe"), ("Berlin", "europe"),
    ("Madrid", "europe"), ("Lisbon", "europe"), ("Prague", "europe"),
    ("Vienna", "europe"), ("Venice", "europe"), ("Florence", "europe"),
    ("Athens", "europe"), ("Istanbul", "europe"), ("Reykjavik", "europe"),
    ("Edinburgh", "europe"), ("Dublin", "europe"), ("Copenhagen", "europe"),
    ("Stockholm", "europe"), ("Oslo", "europe"), ("Helsinki", "europe"),
    ("Zurich", "europe"), ("Brussels", "europe"), ("Budapest", "europe"),
    ("Warsaw", "europe"), ("Krakow", "europe"), ("Moscow", "europe"),
    ("St. Petersburg", "europe"),
    ("New York City", "north-america"), ("Los Angeles", "north-america"),
    ("San Francisco", "north-america"), ("Chicago", "north-america"),
    ("Miami", "north-america"), ("New Orleans", "north-america"),
    ("Seattle", "north-america"), ("Boston", "north-america"),
    ("Washington, D.C.", "north-america"), ("Toronto", "north-america"),
    ("Vancouver", "north-america"), ("Montreal", "north-america"),
    ("Mexico City", "north-america"), ("Havana", "caribbean"),
    ("Honolulu", "pacific"), ("Maui", "pacific"),
    ("Rio de Janeiro", "south-america"), ("Buenos Aires", "south-america"),
    ("Lima", "south-america"), ("Cusco", "south-america"),
    ("Machu Picchu", "south-america"), ("Bogotá", "south-america"),
    ("Galápagos Islands", "south-america"),
    ("Cape Town", "africa"), ("Cairo", "africa"), ("Marrakech", "africa"),
    ("Nairobi", "africa"), ("Serengeti National Park", "africa"),
    ("Petra", "middle-east"), ("Dubai", "middle-east"),
    ("Tel Aviv", "middle-east"), ("Jerusalem", "middle-east"),
    ("Mumbai", "asia"), ("Delhi", "asia"), ("Bangkok", "asia"),
    ("Singapore", "asia"), ("Kuala Lumpur", "asia"), ("Bali", "asia"),
    ("Hanoi", "asia"), ("Ho Chi Minh City", "asia"), ("Hong Kong", "asia"),
    ("Beijing", "asia"), ("Shanghai", "asia"), ("Seoul", "asia"),
    ("Kyoto", "asia"), ("Osaka", "asia"), ("Tokyo", "asia"),
    ("Angkor Wat", "asia"), ("Mount Everest", "asia"),
    ("Sydney", "oceania"), ("Melbourne", "oceania"),
    ("Auckland", "oceania"), ("Queenstown", "oceania"),
    ("Great Barrier Reef", "oceania"),
    ("Grand Canyon", "north-america"), ("Yellowstone National Park", "north-america"),
    ("Yosemite National Park", "north-america"), ("Banff National Park", "north-america"),
    ("Niagara Falls", "north-america"), ("Swiss Alps", "europe"),
    ("French Riviera", "europe"), ("Amalfi Coast", "europe"),
    ("Santorini", "europe"), ("Tuscany", "europe"),
    ("Japanese Alps", "asia"), ("Ha Long Bay", "asia"),
]


def _fetch_destination(item: tuple[str, str]) -> dict | None:
    title, region = item
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "titles": title, "redirects": "1",
        "prop": "extracts|info|pageimages", "inprop": "url",
        "explaintext": "1", "exlimit": "1",
        "piprop": "thumbnail", "pithumbsize": "640",
    }
    data = http.get_json(http.with_query(API, params), timeout=35, retries=2, ua=http.USER_AGENT)
    pages = (data.get("query") or {}).get("pages") or []
    if not pages:
        return None
    page = pages[0]
    extract = util.clean_plain(page.get("extract") or "", max_chars=26000, unescape=False)
    if len(extract) < 180:
        return None
    actual_title = page.get("title") or title
    url = page.get("fullurl") or ("https://en.wikivoyage.org/wiki/" + http.quote(actual_title.replace(" ", "_")))
    summary = util.first_meaningful_paragraph(extract, 340) or util.truncate(extract, 340)
    thumbnail = (page.get("thumbnail") or {}).get("source") or ""
    meta = {
        "pageId": page.get("pageid"),
        "wordCount": len(extract.split()),
        "thumbnail": thumbnail,
        "region": region,
        "site": "wikivoyage.org",
    }
    return make_record(
        "wikivoyage",
        page.get("pageid") or actual_title,
        actual_title,
        url,
        summary=summary,
        text=extract,
        author="Wikivoyage",
        tags=[region, "travel", "wikivoyage", "guide"],
        metrics={"words": len(extract.split())},
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    targets = DESTINATIONS[:16] if quick else DESTINATIONS
    if limit is not None:
        targets = targets[: max(1, int(limit))]
    records, errors = safe_parallel(targets, _fetch_destination, workers=6)
    for err in errors[:8]:
        result.errors.append(f"guide: {err[:110]}")
    for record in records:
        if record:
            result.records.append(record)
    if not result.records:
        raise RuntimeError("Wikivoyage returned no guides.")
    return result
