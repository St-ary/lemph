"""Cleveland Museum of Art connector — open-access artwork metadata and images."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://openaccess-api.clevelandart.org/api/artworks/"


def _creator_name(creators) -> str:
    if not isinstance(creators, list):
        return ""
    names = []
    for creator in creators[:3]:
        if not isinstance(creator, dict):
            continue
        description = util.clean_inline(creator.get("description") or "", 180)
        if description:
            names.append(description)
    return "; ".join(names)


def _parse_artwork(item: dict) -> dict | None:
    artwork_id = item.get("id")
    title = util.clean_plain(item.get("title") or "", max_chars=260, unescape=True)
    if not artwork_id or not title:
        return None
    images = item.get("images") if isinstance(item.get("images"), dict) else {}
    web_image = images.get("web") if isinstance(images.get("web"), dict) else {}
    print_image = images.get("print") if isinstance(images.get("print"), dict) else {}
    thumbnail = str(web_image.get("url") or print_image.get("url") or "").strip()
    if not thumbnail:
        return None
    description = util.strip_html(item.get("description") or "", max_chars=8000)
    did_you_know = util.clean_plain(item.get("did_you_know") or "", max_chars=1200, unescape=True)
    creators = _creator_name(item.get("creators"))
    creation_date = util.clean_inline(item.get("creation_date") or "", 120)
    technique = util.clean_inline(item.get("technique") or "", 160)
    artwork_type = util.clean_inline(item.get("type") or "", 100)
    department = util.clean_inline(item.get("department") or "", 120)
    collection = util.clean_inline(item.get("collection") or "", 120)
    culture = item.get("culture")
    if isinstance(culture, list):
        culture = ", ".join(str(c) for c in culture[:4] if str(c).strip())
    culture = util.clean_inline(culture or "", 160)
    accession = util.clean_inline(item.get("accession_number") or "", 60)
    url = str(item.get("url") or f"https://clevelandart.org/art/{accession}").strip()
    lines = []
    if creators:
        lines.append(f"Artist: {creators}")
    if creation_date:
        lines.append(f"Date: {creation_date}")
    if technique:
        lines.append(f"Technique: {technique}")
    if artwork_type:
        lines.append(f"Type: {artwork_type}")
    if department:
        lines.append(f"Department: {department}")
    if collection:
        lines.append(f"Collection: {collection}")
    if culture:
        lines.append(f"Culture: {culture}")
    if accession:
        lines.append(f"Accession number: {accession}")
    text_bits = []
    if description:
        text_bits.append(description)
    if did_you_know:
        text_bits.append("Did you know: " + did_you_know)
    if lines:
        text_bits.append("\n".join(lines))
    if description:
        summary = util.first_meaningful_paragraph(description, 340)
    else:
        pieces = [title]
        if creators:
            pieces.append(f"by {creators}")
        if creation_date:
            pieces.append(f"({creation_date})")
        if artwork_type or technique:
            pieces.append("— " + ", ".join(x for x in (artwork_type, technique) if x))
        summary = " ".join(pieces)
    tags = [artwork_type, department, collection, "art", "museum", "cleveland"]
    for item_culture in culture.split(","):
        if item_culture.strip():
            tags.append(item_culture.strip())
    meta = {
        "thumbnail": thumbnail,
        "image": thumbnail,
        "accessionNumber": accession,
        "creationDate": creation_date,
        "type": artwork_type,
        "technique": technique,
        "department": department,
        "collection": collection,
        "culture": culture,
        "license": item.get("share_license_status") or "",
        "site": "clevelandart.org",
    }
    return make_record(
        "clevelandart",
        artwork_id,
        title,
        url,
        summary=summary,
        text="\n\n".join(text_bits),
        author=creators.split(";")[0] if creators else "Cleveland Museum of Art",
        tags=tags,
        meta=meta,
    )


def _fetch_page(skip: int) -> list[dict]:
    params = {"has_image": "1", "cc0": "1", "limit": "30", "skip": str(skip)}
    data = http.get_json(
        http.with_query(API, params),
        timeout=30,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    out = []
    for item in (data.get("data") or []) if isinstance(data, dict) else []:
        if isinstance(item, dict):
            record = _parse_artwork(item)
            if record:
                out.append(record)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    skips = [0, 30] if quick else [0, 30, 60, 90, 120, 150]
    if limit is not None:
        skips = [0]
    batches, errors = safe_parallel(skips, _fetch_page, workers=4)
    for err in errors[:6]:
        result.errors.append(f"page: {err[:110]}")
    seen: set[str] = set()
    for batch in batches:
        for record in batch or []:
            if record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            result.records.append(record)
    if quick and limit is None:
        result.records = result.records[:60]
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("Cleveland Museum of Art returned no artworks.")
    return result
