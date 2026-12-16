"""MDN Web Docs connector — search seeds + structured JSON documents."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

SEARCH_API = "https://developer.mozilla.org/api/v1/search"
DOC_BASE = "https://developer.mozilla.org"
SEEDS = [
    "fetch api", "async await", "promise", "array methods", "string methods",
    "object", "javascript classes", "closure", "json", "dom", "event listener",
    "canvas", "webgl", "css grid layout", "flexbox", "css custom properties",
    "media queries", "html elements", "web forms", "web components", "shadow dom",
    "localstorage", "indexeddb", "service worker", "web worker", "websocket",
    "http", "cors", "cookies", "cache api", "url api", "regular expressions",
    "error handling", "map", "set", "iterators", "generators", "javascript modules",
    "javascript guide", "webassembly", "svg", "accessibility", "aria",
    "responsive design", "css animations", "css transitions", "css transforms",
    "box model", "css selectors", "pseudo-classes", "css at-rules",
    "javascript reference", "web apis", "geolocation api", "clipboard api",
    "drag and drop", "file api", "performance api", "intersection observer",
    "abort controller", "streams api", "web crypto api", "webgpu",
]


def _search(seed: str, limit: int) -> list[dict]:
    data = http.get_json(http.with_query(SEARCH_API, {"q": seed, "locale": "en-US"}), timeout=30, retries=2)
    docs = []
    for item in (data.get("documents") or [])[:limit]:
        url = item.get("mdn_url") or ""
        if not url.startswith("/en-US/docs/"):
            continue
        docs.append({"mdn_url": url, "fallback_title": item.get("title") or "", "seed": seed, "score": item.get("score") or 0, "summary": item.get("summary") or ""})
    return docs


def _fetch_doc(candidate: dict) -> dict | None:
    mdn_url = candidate["mdn_url"]
    api_url = f"{DOC_BASE}{http.quote(mdn_url, safe='/%:@-._~')}/index.json"
    data = http.get_json(api_url, timeout=30, retries=1, max_bytes=1_500_000)
    doc = data.get("doc") or {}
    title = util.clean_inline(doc.get("title") or doc.get("pageTitle") or candidate.get("fallback_title") or "", 240)
    summary = util.clean_inline(doc.get("summary") or candidate.get("summary") or "", 420)
    blocks = []
    for block in doc.get("body") or []:
        if not isinstance(block, dict) or block.get("type") != "prose":
            continue
        value = block.get("value") or {}
        heading = util.clean_inline(value.get("title") or "", 180)
        content = util.strip_html(value.get("content") or "")
        if heading:
            blocks.append(heading)
        if content:
            blocks.append(content)
    text = "\n\n".join(b for b in blocks if b).strip()
    if len(text) < 120:
        return None
    parents = [p.get("title") or "" for p in (doc.get("parents") or []) if isinstance(p, dict)]
    slug = doc.get("slug") or candidate.get("mdn_url", "").lower()
    slug_parts = [p for p in slug.split("/") if p]
    tags = [*parents[-3:], *slug_parts[-2:], "mdn", "web", "docs"]
    if not summary:
        summary = util.first_meaningful_paragraph(text, 340)
    url = DOC_BASE + mdn_url
    meta = {
        "mdnUrl": mdn_url,
        "slug": slug,
        "parents": parents[-6:],
        "pageType": doc.get("pageType") or "",
        "locale": doc.get("locale") or "en-US",
        "popularity": doc.get("popularity"),
        "searchSeed": candidate.get("seed") or "",
        "thumbnail": "",
    }
    return make_record(
        "mdn",
        mdn_url,
        title,
        url,
        summary=summary,
        text=text,
        author="MDN Web Docs",
        updated_at=doc.get("modified") or "",
        tags=tags,
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SEARCH_API])
    seeds = SEEDS[:16] if quick else SEEDS
    per_seed = 2 if quick else 4
    candidates: list[dict] = []
    seen: set[str] = set()
    for seed in seeds:
        try:
            found = _search(seed, per_seed + 2)
        except Exception as exc:
            result.errors.append(f"search {seed}: {str(exc)[:110]}")
            continue
        added = 0
        for item in found:
            if item["mdn_url"] in seen:
                continue
            seen.add(item["mdn_url"])
            candidates.append(item)
            added += 1
            if added >= per_seed:
                break
    records, errors = safe_parallel(_fetch_doc, candidates, workers=6)
    for err in errors[:8]:
        result.errors.append(f"doc: {err[:120]}")
    for record in records:
        if record:
            result.records.append(record)
    return result
