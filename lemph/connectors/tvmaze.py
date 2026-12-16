"""TVmaze connector — TV show listings with summaries, ratings, and posters."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult

API = "https://api.tvmaze.com/shows"
PAGES = [0, 1]


def _parse_show(show: dict) -> dict | None:
    show_id = show.get("id")
    name = util.clean_plain(show.get("name") or "", max_chars=240, unescape=True)
    if not show_id or not name:
        return None
    summary_text = util.strip_html(show.get("summary") or "", max_chars=6000)
    image = show.get("image") if isinstance(show.get("image"), dict) else {}
    thumbnail = str(image.get("medium") or image.get("original") or "").strip()
    genres = [str(g).strip() for g in (show.get("genres") or []) if str(g).strip()]
    network = ""
    if isinstance(show.get("network"), dict):
        network = str(show["network"].get("name") or "")
    if not network and isinstance(show.get("webChannel"), dict):
        network = str(show["webChannel"].get("name") or "")
    premiered = show.get("premiered") or ""
    ended = show.get("ended") or ""
    status = util.clean_inline(show.get("status") or "", 60)
    show_type = util.clean_inline(show.get("type") or "", 60)
    language = util.clean_inline(show.get("language") or "", 60)
    runtime = int(show.get("averageRuntime") or show.get("runtime") or 0)
    rating_raw = (show.get("rating") or {}).get("average") if isinstance(show.get("rating"), dict) else None
    try:
        rating = round(float(rating_raw), 1) if rating_raw is not None else None
    except (TypeError, ValueError):
        rating = None
    weight = int(show.get("weight") or 0)
    lines = []
    if genres:
        lines.append("Genres: " + ", ".join(genres))
    if network:
        lines.append(f"Network: {network}")
    if premiered:
        lines.append(f"Premiered: {premiered}")
    if ended:
        lines.append(f"Ended: {ended}")
    if status:
        lines.append(f"Status: {status}")
    if show_type:
        lines.append(f"Type: {show_type}")
    if language:
        lines.append(f"Language: {language}")
    if runtime:
        lines.append(f"Runtime: {runtime} min")
    if rating is not None:
        lines.append(f"Rating: {rating}/10")
    text_bits = []
    if summary_text:
        text_bits.append(summary_text)
    if lines:
        text_bits.append("\n".join(lines))
    if summary_text:
        summary = util.first_meaningful_paragraph(summary_text, 340)
    else:
        summary = f"{name} is a {show_type or 'TV'} show" + (f" on {network}." if network else ".")
    metrics: dict[str, object] = {}
    if rating is not None:
        metrics["rating"] = rating
    if weight:
        metrics["weight"] = weight
    if runtime:
        metrics["runtime"] = runtime
    official = str(show.get("officialSite") or "").strip()
    if not official.startswith(("http://", "https://")):
        official = ""
    meta = {
        "thumbnail": thumbnail,
        "genres": genres,
        "network": network,
        "premiered": premiered,
        "ended": ended,
        "status": status,
        "type": show_type,
        "language": language,
        "runtime": runtime,
        "rating": rating,
        "officialSite": official,
        "site": "tvmaze.com",
    }
    tags = [*genres[:6], show_type, "tv", "show"]
    url = str(show.get("url") or f"https://www.tvmaze.com/shows/{show_id}").strip()
    published = f"{premiered}T00:00:00Z" if len(str(premiered)) == 10 else premiered
    return make_record(
        "tvmaze",
        show_id,
        name,
        url,
        summary=summary,
        text="\n\n".join(text_bits),
        author=network or "TVmaze",
        published_at=published,
        tags=tags,
        metrics=metrics,
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    pages = PAGES[:1] if quick else PAGES
    if limit is not None:
        pages = pages[:1]
    seen: set[str] = set()
    for page in pages:
        try:
            data = http.get_json(
                http.with_query(API, {"page": str(page)}),
                timeout=30,
                retries=1,
                ua=http.USER_AGENT,
                accept="application/json",
            )
        except Exception as exc:
            result.errors.append(f"page {page}: {str(exc)[:110]}")
            continue
        for show in data if isinstance(data, list) else []:
            if not isinstance(show, dict):
                continue
            record = _parse_show(show)
            if not record or record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            result.records.append(record)
    if quick and limit is None:
        result.records = result.records[:60]
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("TVmaze returned no shows.")
    return result
