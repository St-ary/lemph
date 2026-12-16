"""NASA Image Library connector — public space photos with descriptions."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://images-api.nasa.gov/search"
QUERIES = [
    "earth", "moon", "mars", "apollo", "james webb", "hubble", "nebula",
    "galaxy", "black hole", "saturn", "jupiter", "rocket launch",
    "international space station", "astronaut", "space shuttle",
    "solar eclipse", "milky way", "sun", "venus", "mercury", "pluto",
    "asteroid", "comet", "supernova", "spacewalk", "artemis",
    "kennedy space center", "mars rover", "perseverance", "aurora",
]
QUICK_QUERIES = QUERIES[:4]


def _pick_image(item: dict) -> str:
    preferred = ""
    for link in item.get("links") or []:
        if not isinstance(link, dict):
            continue
        href = str(link.get("href") or "")
        if not href.startswith("https://"):
            continue
        low = href.lower()
        if not any(low.endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
            continue
        if "~medium." in low:
            return href[:900]
        if "~small." in low or "~thumb." in low:
            preferred = preferred or href
        preferred = preferred or href
    return preferred[:900]


def _parse_item(item: dict) -> dict | None:
    data_list = item.get("data") or []
    if not data_list or not isinstance(data_list[0], dict):
        return None
    data = data_list[0]
    nasa_id = util.clean_inline(data.get("nasa_id") or "", 120)
    title = util.clean_plain(data.get("title") or "", max_chars=240, unescape=True)
    if not nasa_id or not title:
        return None
    image = _pick_image(item)
    if not image:
        return None
    description = util.clean_plain(
        data.get("description") or data.get("description_508") or "",
        max_chars=12000,
        unescape=True,
    )
    center = util.clean_inline(data.get("center") or "", 80)
    credit = util.clean_inline(data.get("secondary_creator") or data.get("photographer") or "", 160)
    date_created = util.norm_iso(data.get("date_created") or "")
    keywords = [str(k).strip() for k in (data.get("keywords") or []) if str(k).strip()][:12]
    if not description:
        description = f"NASA image {title}" + (f" from {center}." if center else ".")
    summary = util.first_meaningful_paragraph(description, 340) or f"NASA image from {center or 'the NASA Image Library'}."
    text_bits = [description]
    if credit:
        text_bits.append(f"Credit: {credit}")
    if center:
        text_bits.append(f"Center: {center}")
    if date_created:
        text_bits.append(f"Date: {date_created[:10]}")
    if keywords:
        text_bits.append("Keywords: " + ", ".join(keywords))
    url = f"https://images.nasa.gov/details/{http.quote(nasa_id)}"
    meta = {
        "thumbnail": image,
        "image": image,
        "nasaId": nasa_id,
        "center": center,
        "credit": credit,
        "dateCreated": date_created,
        "keywords": keywords,
        "site": "images.nasa.gov",
    }
    return make_record(
        "nasa",
        nasa_id,
        title,
        url,
        summary=summary,
        text="\n\n".join(text_bits),
        author=credit or (f"NASA/{center}" if center else "NASA"),
        published_at=date_created,
        tags=[*keywords[:7], "space", "nasa", "image"],
        meta=meta,
    )


def _fetch_query(spec: tuple[str, int]) -> list[dict]:
    query, page_size = spec
    params = {"q": query, "media_type": "image", "page_size": str(page_size)}
    data = http.get_json(
        http.with_query(API, params),
        timeout=30,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    items = ((data.get("collection") or {}).get("items") or []) if isinstance(data, dict) else []
    out = []
    for item in items:
        if isinstance(item, dict):
            record = _parse_item(item)
            if record:
                out.append(record)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    queries = QUICK_QUERIES if quick else QUERIES
    page_size = 6 if quick else 12
    if limit is not None:
        page_size = min(page_size, max(1, int(limit)))
    batches, errors = safe_parallel([(q, page_size) for q in queries], _fetch_query, workers=5)
    for err in errors[:6]:
        result.errors.append(f"search: {err[:110]}")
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
        raise RuntimeError("NASA Image Library returned no images.")
    return result
