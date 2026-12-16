"""crates.io connector — most-downloaded Rust crates."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://crates.io/api/v1/crates"


def _crate_record(crate: dict, detail: dict | None = None) -> dict:
    name = crate.get("name") or crate.get("id") or ""
    info = (detail or {}).get("crate") or {}
    merged = {**crate, **{k: v for k, v in info.items() if v not in (None, "", [])}}
    description = util.clean_inline(merged.get("description") or "", 420)
    keywords = [k for k in (detail or {}).get("keywords") or [] if isinstance(k, str)]
    categories_raw = (detail or {}).get("categories") or []
    categories = []
    for cat in categories_raw:
        if isinstance(cat, dict):
            slug = cat.get("slug") or cat.get("category") or ""
            if slug:
                categories.append(slug.rsplit("/", 1)[-1])
        elif isinstance(cat, str):
            categories.append(cat)
    homepage = merged.get("homepage") or ""
    repository = merged.get("repository") or ""
    documentation = merged.get("documentation") or ""
    url = f"https://crates.io/crates/{name}"
    tags = ["rust", "crate", *keywords[:6], *categories[:4]]
    text_bits = [description]
    if keywords:
        text_bits.append("Keywords: " + ", ".join(keywords))
    if categories:
        text_bits.append("Categories: " + ", ".join(categories))
    if repository:
        text_bits.append(f"Repository: {repository}")
    if homepage:
        text_bits.append(f"Homepage: {homepage}")
    meta = {
        "version": merged.get("max_stable_version") or merged.get("max_version") or merged.get("newest_version") or "",
        "createdAt": merged.get("created_at") or "",
        "homepage": homepage,
        "repository": repository,
        "documentation": documentation,
        "keywords": keywords[:12],
        "categories": categories[:8],
    }
    return make_record(
        "crates",
        name,
        name,
        url,
        summary=description or f"Rust crate {name} on crates.io.",
        text="\n\n".join(b for b in text_bits if b),
        author=repository.rsplit("/", 2)[-2] if "/" in repository else "",
        published_at=merged.get("created_at") or "",
        updated_at=merged.get("updated_at") or "",
        tags=tags,
        metrics={
            "downloads": int(merged.get("downloads") or 0),
            "recentDownloads": int(merged.get("recent_downloads") or 0),
        },
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    pages = [1] if quick else [1, 2]
    crates: list[dict] = []
    for page in pages:
        try:
            data = http.get_json(http.with_query(API, {"per_page": "100", "sort": "downloads", "page": str(page)}), timeout=40, retries=2)
        except Exception as exc:
            result.errors.append(f"list page {page}: {str(exc)[:140]}")
            continue
        for crate in data.get("crates") or []:
            if isinstance(crate, dict):
                crates.append(crate)
    if quick:
        crates = crates[:50]
    details: dict[str, dict] = {}
    detail_targets = [c.get("name") or c.get("id") for c in crates[: (5 if quick else 45)] if c.get("name") or c.get("id")]

    def get_detail(name: str):
        return http.get_json(f"{API}/{http.quote(name)}", timeout=25, retries=1)

    responses, errors = safe_parallel(detail_targets, get_detail, workers=5)
    for err in errors[:5]:
        result.errors.append(f"detail: {err[:120]}")
    for target, response in zip(detail_targets, responses):
        if isinstance(response, dict):
            details[target] = response
    for crate in crates:
        name = crate.get("name") or crate.get("id")
        if not name:
            continue
        try:
            result.records.append(_crate_record(crate, details.get(name)))
        except Exception as exc:
            result.errors.append(f"{name}: {str(exc)[:100]}")
    return result
