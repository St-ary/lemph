"""Anthropic / Claude connector — developer docs from docs.anthropic.com/llms.txt."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

INDEX = "https://docs.anthropic.com/llms.txt"

PRIORITY = [
    r"/docs/en/home\.md$",
    r"/docs/en/get-started\.md$",
    r"build-with-claude/overview\.md$",
    r"agents-and-tools/tool-use/overview\.md$",
    r"api/messages\.md$",
    r"api/models(?:/|\.md)",
    r"api/overview\.md$",
    r"api/versioning\.md$",
    r"api/errors\.md$",
    r"api/rate-limits\.md$",
    r"prompt-caching",
    r"extended-thinking|adaptive-thinking|thinking",
    r"context-windows",
    r"token-counting",
    r"batch-processing",
    r"files",
    r"streaming",
    r"citations",
    r"vision|pdf",
    r"embeddings",
    r"/mcp",
    r"agent-skills",
    r"agent-sdk/overview",
    r"models/overview|about-claude/models",
    r"glossary",
    r"web-search-tool",
    r"code-execution-tool",
    r"computer-use-tool",
    r"bash-tool",
    r"text-editor-tool",
    r"memory-tool",
    r"tool-search-tool",
    r"context-editing",
    r"compaction\.md",
    r"mid-conversation",
    r"effort",
    r"structured-outputs",
    r"fine-tuning",
    r"service-tiers",
    r"pricing",
    r"security|zero-data-retention",
    r"admin-api|usage-cost",
    r"claude-code",
    r"/sdk/",
]
_FILL_SECTIONS = [
    "Build with Claude", "Messages", "Tool use", "Agent Skills", "Agent SDK",
    "Models", "API reference",
]


def _parse_index() -> list[dict]:
    text = http.get_text(INDEX, timeout=35, retries=2, accept="text/plain, */*")
    entries: list[dict] = []
    seen: set[str] = set()
    section = ""
    subsection = ""
    for line in text.splitlines():
        if line.startswith("### "):
            subsection = line[4:].strip()
            continue
        if line.startswith("## "):
            section = line[3:].strip()
            subsection = ""
            continue
        m = re.search(r"\[([^\]]+)\]\((https://[^)]+\.md)\)(?:\s*-\s*(.*))?$", line.strip())
        if not m:
            continue
        label, url, desc = util.clean_inline(m.group(1), 180), m.group(2), util.clean_inline(m.group(3) or "", 240)
        if "/docs/en/" not in url:
            continue
        if url in seen:
            continue
        seen.add(url)
        entries.append({"label": label, "url": url, "desc": desc, "section": section or "English", "subsection": subsection})
    return entries


def _canonical(url: str) -> str:
    parts = urlsplit(url.split("#", 1)[0].split("?", 1)[0])
    path = parts.path[:-3] if parts.path.endswith(".md") else parts.path
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _select(entries: list[dict], quick: bool) -> list[dict]:
    cap = 22 if quick else 96
    selected: list[dict] = []
    chosen: set[str] = set()
    for pattern in PRIORITY:
        rx = re.compile(pattern, flags=re.I)
        for entry in entries:
            if entry["url"] in chosen:
                continue
            if rx.search(entry["url"]):
                selected.append(entry)
                chosen.add(entry["url"])
                break
        if len(selected) >= (cap - 8 if quick else cap - 22):
            break
    # Fill with docs from core sections, in index order.
    fill_cap = cap - len(selected)
    for section_name in _FILL_SECTIONS:
        if len(selected) >= cap:
            break
        for entry in entries:
            if len(selected) >= cap:
                break
            if entry["url"] in chosen:
                continue
            if entry["section"] != section_name:
                continue
            if "/api/" in entry["url"] and "api/messages" not in entry["url"] and "api/models" not in entry["url"]:
                # Keep beta endpoints from flooding the selection.
                if "beta" in entry["url"]:
                    continue
            selected.append(entry)
            chosen.add(entry["url"])
    # Still short? fill from any remaining docs (non-beta preferred).
    if len(selected) < cap:
        for entry in entries:
            if len(selected) >= cap:
                break
            if entry["url"] in chosen or "beta" in entry["url"]:
                continue
            selected.append(entry)
            chosen.add(entry["url"])
    return selected[:cap]


def _fetch_page(item: dict) -> dict | None:
    url = item["url"]
    raw = http.get_text(url, timeout=30, retries=2, max_bytes=450000, accept="text/markdown, text/plain, */*")
    meta, body = util.split_frontmatter(raw)
    title = util.clean_inline(meta.get("title") or util.extract_markdown_title(body) or item["label"], 240)
    text = util.markdown_to_text(body)
    if len(text) < 60:
        return None
    description = util.clean_inline(meta.get("description") or item.get("desc") or "", 340)
    summary = description or util.first_meaningful_paragraph(text, 340) or f"Anthropic developer documentation: {title}."
    canonical = _canonical(meta.get("url") or url)
    path_parts = [p for p in urlsplit(canonical).path.strip("/").split("/") if p and p not in ("docs", "en")]
    section = item.get("section") or ""
    tags = ["anthropic", "claude", "docs"]
    for part in ([section] if section and section != "English" else []) + path_parts[:5]:
        tags.append(part)
    header = f"Anthropic (Claude) developer documentation · {title}"
    if description:
        header += f" — {description}"
    record = make_record(
        "anthropic",
        canonical,
        title,
        canonical,
        summary=summary,
        text=header + "\n\n" + text,
        author="Anthropic",
        tags=tags,
        meta={
            "section": section,
            "subsection": item.get("subsection") or "",
            "sourceLabel": item["label"],
            "indexDescription": item.get("desc") or "",
        },
    )
    return record


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[INDEX])
    try:
        entries = _parse_index()
    except Exception as exc:
        raise RuntimeError(f"Anthropic docs index failed: {str(exc)[:150]}") from exc
    selected = _select(entries, quick)
    records, errors = safe_parallel(_fetch_page, selected, workers=7)
    for err in errors[:8]:
        result.errors.append(f"page: {err[:130]}")
    for record in records:
        if record:
            result.records.append(record)
    return result
