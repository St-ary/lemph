"""OpenAlex connector — recent open scholarly works with abstracts."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://api.openalex.org/works"
TOPICS = [
    "artificial intelligence", "machine learning", "climate change", "medicine",
    "public health", "neuroscience", "psychology", "economics", "physics",
    "mathematics", "computer science", "engineering", "biology", "chemistry",
    "environmental science", "education", "history", "philosophy", "sociology",
    "nutrition",
]
QUICK_TOPICS = TOPICS[:2]
SELECT = (
    "id,doi,display_name,publication_year,publication_date,language,authorships,"
    "abstract_inverted_index,primary_location,type,cited_by_count,topics"
)


def _abstract_text(inverted: object) -> str:
    if not isinstance(inverted, dict):
        return ""
    positions: list[tuple[int, str]] = []
    for word, locs in inverted.items():
        if not isinstance(locs, list):
            continue
        for pos in locs:
            if isinstance(pos, int):
                positions.append((pos, str(word)))
    positions.sort()
    return " ".join(word for _pos, word in positions)


def _record(work: dict) -> dict | None:
    if not isinstance(work, dict):
        return None
    raw_id = str(work.get("id") or "").rstrip("/")
    work_id = raw_id.rsplit("/", 1)[-1] if raw_id else ""
    title = util.clean_plain(work.get("display_name") or "", max_chars=280, unescape=True)
    abstract = util.clean_plain(_abstract_text(work.get("abstract_inverted_index")), max_chars=12000)
    if not work_id or not title or len(abstract) < 80:
        return None
    doi = str(work.get("doi") or "").strip()
    location = work.get("primary_location") if isinstance(work.get("primary_location"), dict) else {}
    venue = ""
    source_obj = location.get("source") if isinstance(location.get("source"), dict) else {}
    venue = util.clean_inline(source_obj.get("display_name") or "", 160)
    landing = str(location.get("landing_page_url") or "").strip()
    url = doi if doi.startswith(("http://", "https://")) else (landing if landing.startswith(("http://", "https://")) else f"https://openalex.org/{work_id}")
    authors: list[str] = []
    for authorship in work.get("authorships") or []:
        if not isinstance(authorship, dict):
            continue
        author = authorship.get("author") if isinstance(authorship.get("author"), dict) else {}
        name = util.clean_inline(author.get("display_name") or "", 120)
        if name and name not in authors:
            authors.append(name)
        if len(authors) >= 5:
            break
    author = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "") if authors else "OpenAlex"
    topics: list[str] = []
    for topic in work.get("topics") or []:
        if isinstance(topic, dict):
            name = util.clean_inline(topic.get("display_name") or "", 100)
            if name and name not in topics:
                topics.append(name)
        if len(topics) >= 6:
            break
    work_type = util.clean_inline(work.get("type") or "article", 60)
    cited = int(work.get("cited_by_count") or 0)
    published = util.norm_iso(work.get("publication_date") or work.get("publication_year"))
    summary = util.first_meaningful_paragraph(abstract, 360) or f"Research work: {title}"
    bits = [abstract]
    if authors:
        bits.append("Authors: " + ", ".join(authors))
    if venue:
        bits.append(f"Published in: {venue}")
    if topics:
        bits.append("Topics: " + ", ".join(topics))
    meta = {
        "site": "openalex.org",
        "openAlexId": work_id,
        "doi": doi,
        "venue": venue,
        "type": work_type,
        "topics": topics,
        "language": "en",
    }
    tags = [*topics[:5], work_type, "research", "scholarly", "openalex"]
    return make_record(
        "openalex",
        work_id,
        title,
        url,
        summary=summary,
        text="\n\n".join(bits),
        author=author,
        published_at=published,
        tags=tags,
        metrics={"citations": cited},
        meta=meta,
    )


def _fetch_topic(spec: tuple[str, int]) -> list[dict]:
    topic, per_page = spec
    params = {
        "search": topic,
        "per-page": str(per_page),
        "page": "1",
        "filter": "from_publication_date:2023-01-01,to_publication_date:2026-12-31,has_abstract:true,language:en",
        "sort": "publication_date:desc",
        "select": SELECT,
    }
    data = http.get_json(
        http.with_query(API, params),
        timeout=35,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    out: list[dict] = []
    for work in (data.get("results") or []) if isinstance(data, dict) else []:
        record = _record(work)
        if record:
            out.append(record)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    topics = QUICK_TOPICS if quick else TOPICS
    per_page = 20 if quick else 200
    if limit is not None:
        per_page = min(per_page, max(1, int(limit)))
    batches, errors = safe_parallel([(topic, per_page) for topic in topics], _fetch_topic, workers=4)
    for err in errors[:8]:
        result.errors.append(f"topic: {err[:120]}")
    seen: set[str] = set()
    for batch in batches:
        for record in batch or []:
            if record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            result.records.append(record)
    result.records.sort(key=lambda r: (r.get("published_at") or "", int((r.get("metrics") or {}).get("citations") or 0)), reverse=True)
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("OpenAlex returned no works.")
    return result
