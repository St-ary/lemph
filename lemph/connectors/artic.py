"""Art Institute of Chicago connector — public artwork metadata and images."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://api.artic.edu/api/v1/artworks/search"
DEFAULT_IIIF = "https://www.artic.edu/iiif/2"
FIELDS = (
    "id,title,image_id,artist_display,date_display,medium_display,description,"
    "classification_title,department_title,is_public_domain"
)
QUERIES = [
    "impressionism", "landscape painting", "portrait", "sculpture",
    "modern art", "japanese prints", "ancient art", "photography",
    "textile", "ceramics", "armor", "architecture", "drawing",
    "abstract art", "surrealism", "american art", "european painting",
    "african art", "arts of the americas", "contemporary art",
]
QUICK_QUERIES = QUERIES[:4]


def _parse_artwork(item: dict, iiif_url: str) -> dict | None:
    artwork_id = item.get("id")
    title = util.clean_plain(item.get("title") or "", max_chars=260, unescape=True)
    image_id = str(item.get("image_id") or "").strip()
    if not artwork_id or not title or not image_id:
        return None
    artist = util.clean_inline(item.get("artist_display") or "", 220)
    date = util.clean_inline(item.get("date_display") or "", 120)
    medium = util.clean_inline(item.get("medium_display") or "", 160)
    classification = util.clean_inline(item.get("classification_title") or "", 100)
    department = util.clean_inline(item.get("department_title") or "", 120)
    public_domain = bool(item.get("is_public_domain"))
    description = util.strip_html(item.get("description") or "", max_chars=8000)
    detail_lines = []
    if artist:
        detail_lines.append(f"Artist: {artist}")
    if date:
        detail_lines.append(f"Date: {date}")
    if medium:
        detail_lines.append(f"Medium: {medium}")
    if classification:
        detail_lines.append(f"Classification: {classification}")
    if department:
        detail_lines.append(f"Department: {department}")
    text_bits = []
    if description:
        text_bits.append(description)
    if detail_lines:
        text_bits.append("\n".join(detail_lines))
    if description:
        summary = util.first_meaningful_paragraph(description, 340)
    else:
        pieces = [title]
        if artist:
            pieces.append(f"by {artist.splitlines()[0]}")
        if date:
            pieces.append(f"({date})")
        if medium or classification:
            pieces.append("— " + ", ".join(x for x in (medium, classification) if x))
        summary = " ".join(pieces)
    author = artist.splitlines()[0] if artist else "Art Institute of Chicago"
    thumbnail = f"{iiif_url}/{image_id}/full/600,/0/default.jpg"
    url = f"https://www.artic.edu/artworks/{artwork_id}"
    tags = [classification, department, "art", "museum", "painting" if "painting" in classification.lower() else "artwork"]
    if public_domain:
        tags.append("public domain")
    meta = {
        "thumbnail": thumbnail,
        "imageId": image_id,
        "artist": artist,
        "dateDisplay": date,
        "medium": medium,
        "classification": classification,
        "department": department,
        "isPublicDomain": public_domain,
        "site": "artic.edu",
    }
    return make_record(
        "artic",
        artwork_id,
        title,
        url,
        summary=summary,
        text="\n\n".join(text_bits),
        author=author,
        tags=tags,
        meta=meta,
    )


def _fetch_query(spec: tuple[str, int]) -> tuple[list[dict], str]:
    term, count = spec
    params = {"q": term, "limit": str(count), "fields": FIELDS}
    data = http.get_json(
        http.with_query(API, params),
        timeout=30,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    iiif_url = ((data.get("config") or {}).get("iiif_url") or DEFAULT_IIIF).rstrip("/")
    out = []
    for item in (data.get("data") or []) if isinstance(data, dict) else []:
        if isinstance(item, dict):
            record = _parse_artwork(item, iiif_url)
            if record:
                out.append(record)
    return out, iiif_url


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    queries = QUICK_QUERIES if quick else QUERIES
    count = 6 if quick else 12
    if limit is not None:
        count = min(count, max(1, int(limit)))
    batches, errors = safe_parallel([(q, count) for q in queries], _fetch_query, workers=4)
    for err in errors[:6]:
        result.errors.append(f"search: {err[:110]}")
    seen: set[str] = set()
    for batch, _iiif in batches:
        for record in batch or []:
            if record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            result.records.append(record)
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("Art Institute of Chicago returned no artworks.")
    return result
