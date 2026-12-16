"""Vercel connector — Markdown docs pages from vercel.com/llms.txt."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

INDEX = "https://vercel.com/llms.txt"
NEXT_INDEX = "https://nextjs.org/docs/llms.txt"
NEXT_PRIORITY = [
    "/docs/app/getting-started/", "/docs/app/getting-started",
    "/docs/app/api-reference/functions/fetch", "/docs/app/api-reference/functions/revalidate",
    "/docs/app/api-reference/functions/use-router", "/docs/app/api-reference/functions/cookies",
    "/docs/app/api-reference/functions/headers", "/docs/app/api-reference/functions/redirect",
    "/docs/app/api-reference/functions/not-found", "/docs/app/api-reference/functions/generate-metadata",
    "/docs/app/api-reference/functions/generate-static-params", "/docs/app/api-reference/components/image",
    "/docs/app/api-reference/components/link", "/docs/app/api-reference/components/form",
    "/docs/app/api-reference/file-conventions/route", "/docs/app/api-reference/file-conventions/middleware",
    "/docs/app/api-reference/file-conventions/loading", "/docs/app/api-reference/file-conventions/error",
    "/docs/app/api-reference/config/next-config-js", "/docs/app/api-reference/config/typescript",
    "/docs/app/api-reference/cli", "/docs/app/api-reference/edge",
    "/docs/app/guides/caching", "/docs/app/guides/self-hosting", "/docs/app/guides/authentication",
    "/docs/app/guides/environment-variables", "/docs/app/guides/deploying", "/docs/app/guides/testing",
    "/docs/app/guides/upgrading", "/docs/app/guides/streaming", "/docs/app/guides/ai-agents",
    "/docs/app/guides/internationalization", "/docs/app/guides/analytics", "/docs/app/guides/turbopack",
    "/docs/app/api-reference/turbopack",
]


def _next_candidates(quick: bool) -> list[tuple[str, str]]:
    text = http.get_text(NEXT_INDEX, timeout=35, retries=2, accept="text/plain, */*")
    links = re.findall(r"\[([^\]]+)\]\((https?://nextjs\.org/docs/[^)#?]+)\)", text)
    candidates: list[tuple[str, str, int]] = []
    seen: set[str] = set()
    for label, url in links:
        url = url.rstrip("/")
        if url in seen or "/docs/pages/" in url or re.search(r"/docs/\d+/", url):
            continue
        seen.add(url)
        low = url.lower()
        score = 3
        if low.startswith("https://nextjs.org/docs/app/getting-started"):
            score = 0
        elif any(low.startswith("https://nextjs.org" + p) for p in NEXT_PRIORITY):
            score = 1
        elif low.startswith("https://nextjs.org/docs/app/"):
            score = 2
        elif low.startswith("https://nextjs.org/docs"):
            score = 4
        candidates.append((label, url, score))
    candidates.sort(key=lambda item: (item[2], links_index(links, item[1])))
    ordered = [(label, url) for label, url, _score in candidates]
    return ordered[: (8 if quick else 48)]


def links_index(links: list[tuple[str, str]], url: str) -> int:
    for idx, (_label, link) in enumerate(links):
        if link.rstrip("/") == url:
            return idx
    return 9999


def _fetch_next_page(item: tuple[str, str]) -> dict | None:
    label, page_url = item
    raw = http.get_text(page_url + ".md", timeout=30, retries=2, max_bytes=380000, accept="text/markdown, text/plain, */*")
    meta, body = util.split_frontmatter(raw)
    title = util.clean_inline(meta.get("title") or util.extract_markdown_title(body) or label, 240)
    description = util.clean_inline(meta.get("description") or "", 380)
    text = util.markdown_to_text(body)
    if len(text) < 60:
        return None
    summary = description or util.first_meaningful_paragraph(text, 340) or f"Next.js documentation: {title}."
    canonical = meta.get("url") or page_url
    parts = [p for p in urlsplit(canonical).path.strip("/").split("/") if p and p not in ("docs", "app", "api-reference")]
    tags = ["nextjs", "vercel", "docs", *parts[:6]]
    updated = meta.get("lastupdated") or meta.get("last_updated") or ""
    header = f"Next.js documentation · {title}"
    if description:
        header += f" — {description}"
    return make_record(
        "vercel",
        canonical,
        title,
        canonical,
        summary=summary,
        text=header + "\n\n" + text,
        author="Vercel",
        updated_at=updated,
        tags=tags,
        meta={"framework": "Next.js", "section": parts[0] if parts else "docs", "lastUpdated": updated},
    )


def _canonical(url: str) -> str:
    parts = urlsplit(url.split("#", 1)[0])
    path = parts.path
    if path.endswith(".md"):
        path = path[:-3]
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _parse_index() -> list[tuple[str, str]]:
    text = http.get_text(INDEX, timeout=35, retries=2, accept="text/plain, */*")
    links = re.findall(r"\[([^\]]+)\]\((https?://[^)]+)\)", text)
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for label, raw_url in links:
        if ".md" not in raw_url:
            continue
        clean = raw_url.split("#", 1)[0].split("?", 1)[0]
        parts = urlsplit(clean)
        if parts.netloc != "vercel.com" or not parts.path.startswith("/docs"):
            continue
        if clean in seen:
            continue
        seen.add(clean)
        out.append((util.clean_inline(label, 200), clean))
    return out


def _fetch_page(item: tuple[str, str]) -> dict | None:
    label, url = item
    raw = http.get_text(url, timeout=30, retries=2, max_bytes=350000, accept="text/markdown, text/plain, */*")
    meta, body = util.split_frontmatter(raw)
    title = util.clean_inline(meta.get("title") or util.extract_markdown_title(body) or label, 240)
    description = util.clean_inline(meta.get("description") or "", 380)
    text = util.markdown_to_text(body)
    if len(text) < 80:
        return None
    summary = description or util.first_meaningful_paragraph(text, 340) or f"Vercel documentation: {title}."
    canonical = _canonical(meta.get("url") or url)
    path = urlsplit(canonical).path.strip("/")
    parts = [p for p in path.split("/") if p and p != "docs"]
    tags = ["vercel", *parts[:6], "docs"]
    header = f"Vercel documentation · {title}"
    if description:
        header += f" — {description}"
    published = meta.get("last_updated") or ""
    record = make_record(
        "vercel",
        canonical,
        title,
        canonical,
        summary=summary,
        text=header + "\n\n" + text,
        author="Vercel",
        published_at="",
        updated_at=published,
        tags=tags,
        meta={
            "section": parts[0] if parts else "docs",
            "lastUpdated": published,
            "related": [r for r in re.findall(r"^\s*-\s+(/\S+)\s*$", raw[:4000], flags=re.M)][:8],
        },
    )
    return record


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[INDEX])
    try:
        items = _parse_index()
    except Exception as exc:
        raise RuntimeError(f"Vercel index failed: {str(exc)[:150]}") from exc
    if quick:
        # Keep a spread across the docs index rather than only the first pages.
        step = max(1, len(items) // 16)
        items = items[::step][:16]
    else:
        items = items[:90]
    pages, errors = safe_parallel(_fetch_page, items, workers=6)
    for err in errors[:6]:
        result.errors.append(f"Vercel page: {err[:130]}")
    for record in pages:
        if record:
            result.records.append(record)
    # Next.js is Vercel's framework; keep its core docs on the same shelf.
    try:
        next_items = _next_candidates(quick)
        result.endpoints.append(NEXT_INDEX)
    except Exception as exc:
        next_items = []
        result.errors.append(f"Next.js index: {str(exc)[:130]}")
    if next_items:
        next_pages, next_errors = safe_parallel(_fetch_next_page, next_items, workers=6)
        for err in next_errors[:4]:
            result.errors.append(f"Next.js page: {err[:130]}")
        for record in next_pages:
            if record:
                result.records.append(record)
    return result
