"""f34rless.dev connector — crawls every page from the public sitemap and site links."""

from __future__ import annotations

import re
from collections import deque
from urllib.parse import urljoin, urlsplit

from .. import http, pagefetch, util
from ..normalize import make_record
from .base import ConnectorResult

BASE = "https://f34rless.dev"
SITEMAP = BASE + "/sitemap.xml"
_IMG_RE = re.compile(r'(?:src|href)="([^"]+\.(?:png|jpe?g|webp|avif|gif))"', re.I)
_LOC_RE = re.compile(r"<loc>\s*([^<]+?)\s*</loc>", re.I)
_SKIP_EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".ico", ".css", ".js", ".xml", ".json", ".pdf")


def _normalize_url(raw: str) -> str:
    parsed = urlsplit(raw)
    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/")
    return f"{BASE}{path}"


def _is_page_link(url: str) -> bool:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or parts.hostname not in ("f34rless.dev", "www.f34rless.dev"):
        return False
    path = parts.path or "/"
    low = path.lower()
    if any(low.endswith(ext) for ext in _SKIP_EXT):
        return False
    if any(part in low for part in ("/login", "/signin", "/signup", "/cdn-cgi/")):
        return False
    return True


def _pick_image(html: str, page_image: str, path: str) -> str:
    candidates: list[str] = []
    for raw in _IMG_RE.findall(html or ""):
        absolute = urljoin(BASE + "/", raw)
        if absolute.startswith("https://f34rless.dev/") and not any(
            skip in absolute for skip in ("favicon", "social-preview", "f34rless.webp")
        ):
            candidates.append(absolute)
    preferred = [u for u in candidates if "/artwork/" in u or "/projects/" in u or "/brand/" in u]
    if preferred:
        return preferred[0][:900]
    if candidates:
        return candidates[0][:900]
    return (page_image or "")[:900]


def _record_for(url: str, html: str, extracted: dict) -> dict | None:
    title = util.clean_plain(extracted.get("title") or "", max_chars=240, unescape=True)
    text = util.clean_plain(extracted.get("text") or "", max_chars=18000, unescape=False)
    if not title or len(text) < 80:
        return None
    summary = util.clean_inline(
        extracted.get("description") or util.first_meaningful_paragraph(text, 340) or title,
        460,
    )
    path = urlsplit(url).path or "/"
    segments = [seg for seg in path.strip("/").split("/") if seg]
    section = segments[0] if segments else "home"
    tags = [section, "f34rless", "portfolio"]
    if len(segments) > 1:
        tags.append(segments[1])
    image = _pick_image(html, extracted.get("image") or "", path)
    meta = {
        "thumbnail": image,
        "image": image,
        "section": section,
        "site": "f34rless.dev",
        "pageUrl": url,
    }
    return make_record(
        "f34rless",
        path or "/",
        title,
        url,
        summary=summary,
        text=text,
        author="f34rless",
        tags=tags,
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SITEMAP])
    try:
        sitemap = http.get_text(
            SITEMAP, timeout=25, retries=1, max_bytes=400_000, ua=http.USER_AGENT,
            accept="application/xml, text/xml, */*",
        )
    except Exception as exc:
        result.errors.append(f"sitemap: {str(exc)[:120]}")
        sitemap = ""
    discovered: list[str] = []
    seen: set[str] = set()
    for raw in _LOC_RE.findall(sitemap):
        url = _normalize_url(raw.strip())
        if _is_page_link(url) and url not in seen:
            seen.add(url)
            discovered.append(url)
    if not discovered:
        discovered = [BASE + "/"]
        seen.add(BASE + "/")
    max_pages = 120 if not quick else 6
    if limit is not None:
        max_pages = max(1, int(limit))
    pages: dict[str, str] = {}
    queue: deque[str] = deque(discovered[:max_pages])
    # Crawl all sitemap pages and follow any new same-site links found on them.
    while queue and len(pages) < max_pages:
        url = queue.popleft()
        if url in pages:
            continue
        try:
            html = http.get_text(
                url, timeout=20, retries=1, max_bytes=900_000, ua=http.BROWSER_UA,
                headers={"Accept-Language": "en-US,en;q=0.9"},
                accept="text/html,application/xhtml+xml,*/*",
            )
        except Exception as exc:
            result.errors.append(f"{url}: {str(exc)[:100]}")
            continue
        pages[url] = html
        for href in re.findall(r'href="(/[^"#?]*)"', html):
            candidate = _normalize_url(urljoin(BASE + "/", href))
            if _is_page_link(candidate) and candidate not in seen and len(pages) + len(queue) < max_pages:
                seen.add(candidate)
                queue.append(candidate)
    for url, html in pages.items():
        try:
            extracted = pagefetch.extract_page(html, url)
        except Exception as exc:
            result.errors.append(f"extract {url}: {str(exc)[:100]}")
            continue
        if not extracted or not extracted.get("title"):
            continue
        record = _record_for(url, html, extracted)
        if record:
            result.records.append(record)
    result.records.sort(key=lambda r: (r.get("url") != BASE + "/", r.get("url") or ""))
    if not result.records:
        raise RuntimeError("f34rless.dev returned no readable pages.")
    return result
