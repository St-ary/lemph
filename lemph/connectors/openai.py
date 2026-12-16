"""OpenAI / ChatGPT connector — Markdown docs from OpenAI and ChatGPT indexes."""

from __future__ import annotations

import re
from urllib.parse import urlsplit, urlunsplit

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

INDEXES = [
    ("api-docs", "https://developers.openai.com/api/docs/llms.txt"),
    ("api-reference", "https://developers.openai.com/api/reference/llms.txt"),
    ("cookbook", "https://developers.openai.com/cookbook/llms.txt"),
    ("chatgpt-codex", "https://developers.openai.com/codex/llms.txt"),
]
PRIORITY_WORDS = [
    "quickstart", "concepts", "latest-model", "function-calling", "structured-outputs",
    "responses", "agents", "tools", "web-search", "file-search", "retrieval", "embeddings",
    "images", "audio", "speech", "realtime", "fine-tuning", "batch", "files", "evals",
    "reasoning", "prompt", "safety", "rate-limits", "production", "error", "migration",
    "conversation-state", "streaming", "background", "data-retrieval", "vector",
    "codex-manual", "agents-md", "mcp", "subagents", "skills", "cli", "ide", "cloud",
    "config", "hooks", "rules", "app", "administration", "use-cases", "gpt-oss",
    "evaluation", "guardrails", "rag", "classification", "summarization", "translation",
]


def _canonical(url: str) -> str:
    parts = urlsplit(url.split("#", 1)[0].split("?", 1)[0])
    path = parts.path
    if path.endswith(".md"):
        path = path[:-3]
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def _parse_index(kind: str, url: str) -> tuple[list[tuple[str, str, str]], str | None]:
    try:
        text = http.get_text(url, timeout=35, retries=2, accept="text/plain, */*")
    except Exception as exc:
        return [], f"{kind}: {str(exc)[:130]}"
    links = re.findall(r"\[([^\]]+)\]\((https?://[^)]+)\)", text)
    out = []
    seen = set()
    for label, link in links:
        if ".md" not in link or "llms" in link:
            continue
        clean = link.split("#", 1)[0]
        if clean in seen:
            continue
        seen.add(clean)
        out.append((kind, util.clean_inline(label, 200), clean))
    return out, None


def _priority(kind: str, label: str, url: str) -> int:
    if kind == "api-reference":
        return 2
    low = (url + " " + label).lower()
    for idx, word in enumerate(PRIORITY_WORDS):
        if word in low:
            return 0 if idx < 36 else 1
    return 3


def _select(candidates: list[tuple[str, str, str]], quick: bool) -> list[tuple[str, str, str]]:
    quotas = {"api-docs": 14 if quick else 62, "api-reference": 4 if quick else 16, "cookbook": 4 if quick else 18, "chatgpt-codex": 4 if quick else 24}
    selected: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for kind, quota in quotas.items():
        group = [c for c in candidates if c[0] == kind]
        # Deduplicate URLs within a group.
        unique = []
        for item in group:
            if item[2] in seen:
                continue
            seen.add(item[2])
            unique.append(item)
        unique.sort(key=lambda item: (_priority(*item), group.index(item)))
        take = unique[:quota]
        if kind != "api-docs" and kind != "api-reference":
            take.sort(key=lambda item: group.index(item))
        selected.extend(take)
    # Ensure unique across all groups after ordering.
    final = []
    seen2 = set()
    for item in selected:
        if item[2] in seen2:
            continue
        seen2.add(item[2])
        final.append(item)
    return final


def _fetch_page(item: tuple[str, str, str]) -> dict | None:
    kind, label, url = item
    raw = http.get_text(url, timeout=30, retries=2, max_bytes=380000, accept="text/markdown, text/plain, */*")
    meta, body = util.split_frontmatter(raw)
    title = util.clean_inline(meta.get("title") or util.extract_markdown_title(body) or label, 240)
    description = util.clean_inline(meta.get("description") or "", 380)
    text = util.markdown_to_text(body)
    if len(text) < 60:
        return None
    summary = description or util.first_meaningful_paragraph(text, 340) or f"OpenAI developer documentation: {title}."
    canonical = _canonical(meta.get("url") or url)
    parts = urlsplit(canonical)
    path_parts = [p for p in parts.path.strip("/").split("/") if p and p not in ("api", "docs", "guides", "reference", "resources", "methods", "cookbook", "articles", "guides", "docs") ]
    tags = ["openai", "docs", *path_parts[:6]]
    if "learn.chatgpt.com" in parts.netloc or "codex" in " ".join(path_parts).lower():
        tags.extend(["chatgpt", "codex"])
    if kind == "cookbook":
        tags.append("cookbook")
    header_bits = ["OpenAI developer documentation"]
    if description:
        header_bits[0] += f" · {title} — {description}"
    else:
        header_bits[0] += f" · {title}"
    record = make_record(
        "openai",
        canonical,
        title,
        canonical,
        summary=summary,
        text="\n\n".join([header_bits[0], text]),
        author="OpenAI",
        tags=tags,
        meta={
            "collection": kind,
            "sourceLabel": label,
            "updated": meta.get("last_updated") or meta.get("updated") or "",
        },
    )
    return record


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult()
    candidates: list[tuple[str, str, str]] = []
    for kind, url in INDEXES:
        result.endpoints.append(url)
        items, error = _parse_index(kind, url)
        if error:
            result.errors.append(error)
        candidates.extend(items)
    if not candidates:
        raise RuntimeError("OpenAI documentation indexes could not be loaded.")
    selected = _select(candidates, quick)
    records, errors = safe_parallel(_fetch_page, selected, workers=7)
    for err in errors[:8]:
        result.errors.append(f"page: {err[:130]}")
    for record in records:
        if record:
            result.records.append(record)
    return result
