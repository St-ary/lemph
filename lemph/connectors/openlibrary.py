"""Open Library connector — book metadata and cover images from the public API."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://openlibrary.org/search.json"

QUERIES = [
    "python", "javascript", "machine learning", "artificial intelligence",
    "history", "science fiction", "cooking", "business", "self-help",
    "design", "psychology", "fantasy",
]
QUICK_QUERIES = QUERIES[:4]
FIELDS = "key,title,author_name,first_publish_year,cover_i,subject,edition_count,ratings_average,ratings_count,first_sentence,language"


def _fetch_query(term: str) -> list[dict]:
    params = {"q": term, "limit": "20", "fields": FIELDS, "language": "eng"}
    data = http.get_json(http.with_query(API, params), timeout=25, retries=2, ua=http.BROWSER_UA)
    docs = data.get("docs") if isinstance(data, dict) else []
    out: list[dict] = []
    for item in docs or []:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key") or "")
        title = util.clean_plain(item.get("title") or "", max_chars=300, unescape=True)
        if not key or not title:
            continue
        authors = [str(a) for a in (item.get("author_name") or []) if str(a).strip()][:4]
        subjects = [str(s) for s in (item.get("subject") or []) if str(s).strip()][:10]
        year = item.get("first_publish_year")
        sentence = item.get("first_sentence")
        if isinstance(sentence, list):
            sentence = " ".join(str(x) for x in sentence[:2])
        sentence = util.strip_html(sentence or "", max_chars=1400)
        summary_bits = [title]
        if authors:
            summary_bits.append("by " + ", ".join(authors))
        if year:
            summary_bits.append(f"({year})")
        summary = " ".join(summary_bits) + "."
        if subjects:
            summary += " Subjects: " + ", ".join(subjects[:5]) + "."
        text_bits = [sentence] if sentence else []
        if subjects:
            text_bits.append("Subjects: " + ", ".join(subjects))
        text_bits.append(f"First published: {year}." if year else "")
        cover_id = item.get("cover_i")
        image = f"https://covers.openlibrary.org/b/id/{cover_id}-M.jpg" if cover_id else ""
        meta = {
            "thumbnail": image,
            "coverId": cover_id,
            "firstPublishYear": year,
            "subjects": subjects,
            "editionCount": item.get("edition_count") or 0,
            "ratingsAverage": item.get("ratings_average"),
            "ratingsCount": item.get("ratings_count") or 0,
            "site": "openlibrary.org",
        }
        metrics = {}
        if item.get("ratings_count"):
            metrics["ratings"] = int(item.get("ratings_count") or 0)
        result_rec = make_record(
            "openlibrary",
            key,
            title,
            f"https://openlibrary.org{key}",
            summary=util.clean_plain(summary, max_chars=480, unescape=False),
            text=util.clean_plain("\n\n".join(t for t in text_bits if t), max_chars=6000, unescape=False),
            author=", ".join(authors),
            published_at=f"{int(year)}-01-01T00:00:00Z" if isinstance(year, int) else "",
            tags=[*subjects[:6], "books", "openlibrary", term],
            metrics=metrics,
            meta=meta,
        )
        out.append(result_rec)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    terms = QUICK_QUERIES if quick else QUERIES
    batches, errors = safe_parallel(terms, _fetch_query, workers=4)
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
