"""DEV Community connector — top articles with full Markdown bodies."""

from __future__ import annotations

import time

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

LIST_API = "https://dev.to/api/articles"
DETAIL_API = "https://dev.to/api/articles/{id}"


def _detail(article: dict) -> dict:
    time.sleep(0.12)
    item = http.get_json(DETAIL_API.format(id=article["id"]), timeout=25, retries=1)
    return item if isinstance(item, dict) else {}


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[LIST_API, DETAIL_API])
    per_page = 15 if quick else 60
    params = {"top": "365", "per_page": str(per_page), "page": "1"}
    try:
        articles = http.get_json(http.with_query(LIST_API, params), timeout=35, retries=2)
    except Exception as exc:
        raise RuntimeError(f"DEV articles list failed: {str(exc)[:150]}") from exc
    if not isinstance(articles, list):
        raise RuntimeError("DEV articles list returned an unexpected payload.")
    articles = [a for a in articles if isinstance(a, dict) and a.get("id") and a.get("title")][:per_page]
    details, errors = safe_parallel(_detail, articles, workers=3)
    for err in errors[:6]:
        result.errors.append(f"detail: {err[:120]}")
    detail_by_id = {a["id"]: d for a, d in zip(articles, details) if d}
    for article in articles:
        detail = detail_by_id.get(article["id"], {})
        merged = {**article, **detail}
        body_md = merged.get("body_markdown") or ""
        body_text = util.rich_text_to_text(body_md, max_chars=22000) if body_md else ""
        description = util.clean_inline(merged.get("description") or "", 380)
        if not description and body_text:
            description = util.first_meaningful_paragraph(body_text, 340)
        title = util.clean_plain(merged.get("title") or "", unescape=True)
        if not title:
            continue
        author_user = merged.get("user") or {}
        if isinstance(author_user, dict):
            author = author_user.get("name") or author_user.get("username") or ""
        else:
            author = ""
        tags = [str(t) for t in (merged.get("tags") or []) if str(t).strip()]
        if not tags and merged.get("tag_list"):
            tags = [str(t) for t in merged["tag_list"]]
        reactions = int(merged.get("positive_reactions_count") or merged.get("public_reactions_count") or 0)
        comments = int(merged.get("comments_count") or 0)
        minutes = int(merged.get("reading_time_minutes") or 0)
        meta = {
            "username": (author_user.get("username") if isinstance(author_user, dict) else "") or "",
            "canonicalUrl": merged.get("canonical_url") or "",
            "tags": tags[:10],
            "readingTimeMinutes": minutes,
            "description": description,
            "hasFullBody": bool(body_text),
            "thumbnail": merged.get("cover_image") or merged.get("social_image") or "",
        }
        text_bits = []
        if description:
            text_bits.append(description)
        if body_text:
            text_bits.append(body_text)
        url = merged.get("url") or f"https://dev.to/{meta['username'] or 'article'}/{merged.get('slug') or merged['id']}"
        record = make_record(
            "devto",
            merged["id"],
            title,
            url,
            summary=description or f"Developer article on DEV Community.",
            text="\n\n".join(text_bits),
            author=author,
            published_at=merged.get("published_at") or merged.get("published_timestamp") or "",
            updated_at=merged.get("edited_at") or "",
            tags=[*tags[:9], "devto", "article"],
            metrics={"reactions": reactions, "comments": comments, "minutes": minutes},
            meta=meta,
        )
        result.records.append(record)
    result.records.sort(key=lambda r: int((r.get("metrics") or {}).get("reactions") or 0), reverse=True)
    return result
