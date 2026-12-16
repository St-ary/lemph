"""Hacker News connector — Algolia search API for stories and discussions."""

from __future__ import annotations

import time

from .. import http, pagefetch, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

BASE = "https://hn.algolia.com/api/v1/search"
BASE_DATE = "https://hn.algolia.com/api/v1/search_by_date"


def _record(hit: dict) -> dict:
    object_id = str(hit.get("objectID") or "")
    title = hit.get("title") or hit.get("story_title") or ""
    hn_url = f"https://news.ycombinator.com/item?id={object_id}"
    url = hit.get("url") or hn_url
    story_text = util.strip_html(hit.get("story_text") or "", max_chars=16000)
    points = int(hit.get("points") or 0)
    comments = int(hit.get("num_comments") or 0)
    author = hit.get("author") or ""
    created = hit.get("created_at") or ""
    domain = ""
    try:
        from urllib.parse import urlsplit

        domain = urlsplit(url).netloc.lower().removeprefix("www.")
    except Exception:
        pass
    if story_text:
        summary = util.truncate(story_text, 340)
    else:
        summary = f"Hacker News discussion with {points:,} points and {comments:,} comments."
    text_bits = []
    if story_text:
        text_bits.append(story_text)
    if domain:
        text_bits.append(f"Linked from {domain}.")
    tags = ["hackernews"]
    if domain:
        tags.append(domain)
    if hit.get("_tags"):
        if "show_hn" in hit["_tags"]:
            tags.append("show-hn")
        if "ask_hn" in hit["_tags"]:
            tags.append("ask-hn")
    meta = {
        "hnId": object_id,
        "hnUrl": hn_url,
        "points": points,
        "comments": comments,
        "domain": domain,
        "discussionUrl": f"https://news.ycombinator.com/item?id={object_id}",
    }
    return make_record(
        "hackernews",
        object_id,
        title,
        url,
        summary=summary,
        text="\n\n".join(text_bits),
        author=author,
        published_at=created,
        tags=tags,
        metrics={"points": points, "comments": comments},
        meta=meta,
    )


def _collect(url: str, params: dict, label: str, result: ConnectorResult, pages: int, hits: int):
    for page in range(pages):
        query = dict(params)
        query["hitsPerPage"] = str(hits)
        query["page"] = str(page)
        try:
            data = http.get_json(http.with_query(url, query), timeout=35, retries=2)
        except Exception as exc:
            result.errors.append(f"{label}: {str(exc)[:120]}")
            break
        batch = data.get("hits") or []
        for hit in batch:
            if hit.get("title"):
                result.records.append(_record(hit))
        if len(batch) < hits or page + 1 >= (data.get("nbPages") or 0):
            break
        time.sleep(0.25)
    endpoint = http.with_query(url, params)
    if endpoint not in result.endpoints:
        result.endpoints.append(endpoint)


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult()
    if quick:
        _collect(BASE, {"tags": "story", "numericFilters": "points>500"}, "top", result, 1, 100)
        _collect(BASE_DATE, {"tags": "story", "numericFilters": "points>50"}, "recent", result, 1, 60)
        _collect(BASE, {"tags": "ask_hn"}, "ask", result, 1, 25)
        _collect(BASE, {"tags": "show_hn"}, "show", result, 1, 25)
    else:
        _collect(BASE, {"tags": "story", "numericFilters": "points>500"}, "top", result, 3, 100)
        _collect(BASE_DATE, {"tags": "story", "numericFilters": "points>100"}, "recent", result, 2, 100)
        _collect(BASE, {"tags": "ask_hn", "numericFilters": "points>40"}, "ask", result, 1, 100)
        _collect(BASE, {"tags": "show_hn", "numericFilters": "points>100"}, "show", result, 1, 100)
    result.endpoints.insert(0, BASE)
    _enrich_linked_pages(result, quick=quick)
    return result


def _enrich_linked_pages(result: ConnectorResult, *, quick: bool) -> None:
    """Fetch the actual linked article for top link posts and attach its text."""
    cap = 10 if quick else 140
    ranked = sorted(
        result.records,
        key=lambda r: int((r.get("metrics") or {}).get("points") or 0),
        reverse=True,
    )
    by_url: dict[str, list[dict]] = {}
    targets: list[str] = []
    for record in ranked:
        url = (record.get("url") or "").strip()
        if url in by_url:
            by_url[url].append(record)
            continue
        if len(targets) >= cap:
            continue
        if not pagefetch.page_candidate(url):
            continue
        meta = record.get("meta") or {}
        if url == meta.get("hnUrl"):
            continue
        by_url[url] = [record]
        targets.append(url)
    if not targets:
        return
    result.endpoints.append("external linked pages")
    pages, _errors = safe_parallel(targets, lambda u: pagefetch.fetch_page(u, timeout=8.0), workers=8)
    failed = 0
    for url, page in zip(targets, pages):
        if page and page.get("ok"):
            for record in by_url[url]:
                pagefetch.apply_page(record, page)
        else:
            failed += 1
    if failed:
        result.errors.append(f"{failed} of {len(targets)} linked pages unavailable")
