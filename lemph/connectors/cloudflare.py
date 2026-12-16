"""Cloudflare Docs connector — product indexes from developers.cloudflare.com."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

ROOT_INDEX = "https://developers.cloudflare.com/llms.txt"
PRODUCTS = [
    "workers", "workers-ai", "ai-gateway", "ai-search", "pages", "r2", "d1",
    "kv", "durable-objects", "queues", "hyperdrive", "vectorize", "dns", "ssl",
    "waf", "cloudflare-one", "tunnel", "cache", "rules", "turnstile", "containers",
]
QUICK_PRODUCTS = ["workers", "r2", "d1", "dns"]


def _canonical(url: str) -> str:
    parts = urlsplit(url.split("#", 1)[0].split("?", 1)[0])
    path = parts.path
    if path.endswith("/index.md"):
        path = path[: -len("index.md")]
    elif path.endswith(".md"):
        path = path[:-3]
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _product_pages(product: str, count: int) -> list[tuple[str, str]]:
    text = http.get_text(f"https://developers.cloudflare.com/{product}/llms.txt", timeout=35, retries=2, accept="text/plain, */*")
    links = re.findall(r"\[([^\]]+)\]\((https?://[^)]+)\)", text)
    pages: list[tuple[str, str]] = []
    seen: set[str] = set()
    for label, url in links:
        if ".md" not in url or "llms" in url:
            continue
        if "developers.cloudflare.com" not in url:
            continue
        clean = url.split("#", 1)[0]
        if clean in seen:
            continue
        seen.add(clean)
        pages.append((util.clean_inline(label, 200), clean))
        if len(pages) >= count:
            break
    return pages


def _fetch_page(item: tuple[str, str, str]) -> dict | None:
    product, label, url = item
    raw = http.get_text(url, timeout=30, retries=2, max_bytes=420000, accept="text/markdown, text/plain, */*")
    meta, body = util.split_frontmatter(raw)
    title = util.clean_inline(meta.get("title") or util.extract_markdown_title(body) or label, 240)
    description = util.clean_inline(meta.get("description") or "", 380)
    text = util.markdown_to_text(body)
    if len(text) < 80:
        return None
    summary = description or util.first_meaningful_paragraph(text, 340) or f"Cloudflare {product} documentation: {title}."
    canonical = _canonical(url)
    path = urlsplit(canonical).path.strip("/")
    path_parts = [p for p in path.split("/") if p and p != product]
    tags = [product, "cloudflare", *path_parts[:5], "docs"]
    header = f"Cloudflare {product.replace('-', ' ').title()} documentation · {title}"
    if description:
        header += f" — {description}"
    record = make_record(
        "cloudflare",
        canonical,
        title,
        canonical,
        summary=summary,
        text=header + "\n\n" + text,
        author="Cloudflare",
        tags=tags,
        meta={
            "product": product,
            "section": path_parts[0] if path_parts else "overview",
        },
    )
    return record


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[ROOT_INDEX])
    products = QUICK_PRODUCTS if quick else PRODUCTS
    per_product = 4 if quick else 6
    items: list[tuple[str, str, str]] = []
    for product in products:
        try:
            pages = _product_pages(product, per_product)
        except Exception as exc:
            result.errors.append(f"{product} index: {str(exc)[:120]}")
            continue
        for label, url in pages:
            items.append((product, label, url))
        if len(items) >= (18 if quick else 150):
            break
    records, errors = safe_parallel(_fetch_page, items, workers=7)
    for err in errors[:8]:
        result.errors.append(f"page: {err[:130]}")
    for record in records:
        if record:
            result.records.append(record)
    return result
