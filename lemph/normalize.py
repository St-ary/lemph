"""Record schema and normalization for crawled documents."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from . import util

MAX_TEXT_CHARS = 32000
MAX_SUMMARY_CHARS = 520
RECORD_FIELDS = (
    "source", "external_id", "url", "title", "summary", "text", "author",
    "published_at", "updated_at", "tags", "metrics", "meta", "crawled_at",
)


def _clean_json(value: Any, *, depth: int = 0, str_limit: int = 1200) -> Any:
    """Bound untrusted metadata to small JSON-safe values."""
    if value is None or isinstance(value, (bool, int, float)):
        if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
            return None
        return value
    if isinstance(value, str):
        text = util.clean_plain(value, max_chars=str_limit)
        return text
    if depth >= 4:
        return None
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for idx, (key, item) in enumerate(value.items()):
            if idx >= 30:
                break
            clean_key = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(key))[:48] or "key"
            cleaned = _clean_json(item, depth=depth + 1, str_limit=str_limit)
            if cleaned is not None and cleaned != "" and cleaned != [] and cleaned != {}:
                out[clean_key] = cleaned
        return out
    if isinstance(value, (list, tuple, set)):
        out_list = []
        for idx, item in enumerate(value):
            if idx >= 24:
                break
            cleaned = _clean_json(item, depth=depth + 1, str_limit=str_limit)
            if cleaned is not None and cleaned != "" and cleaned != [] and cleaned != {}:
                out_list.append(cleaned)
        return out_list
    return None


def make_record(
    source: str,
    external_id: Any,
    title: Any,
    url: Any,
    *,
    summary: Any = "",
    text: Any = "",
    author: Any = "",
    published_at: Any = "",
    updated_at: Any = "",
    tags: Any = None,
    metrics: Any = None,
    meta: Any = None,
    crawled_at: str | None = None,
) -> dict:
    """Create one normalized, JSON-safe record.

    Connectors pass already-extracted plain text (or markdown run through
    markdown_to_text); this function cleans whitespace/control characters and
    enforces size limits so remote shards stay predictable.
    """
    ext_id = util.clean_inline(str(external_id) if external_id is not None else "", 240)
    clean_title = util.clean_inline(title, 280)
    clean_url = str(url or "").strip()
    if clean_url and not re.match(r"^https?://", clean_url, flags=re.I):
        clean_url = "https://" + clean_url.lstrip("/")
    clean_summary = util.clean_inline(summary, MAX_SUMMARY_CHARS)
    clean_text = util.clean_plain(text, max_chars=MAX_TEXT_CHARS, unescape=False)
    if len(clean_summary) > MAX_SUMMARY_CHARS - 1 and len(clean_text) > len(clean_summary):
        # clean_inline already truncates with an ellipsis; keep as is.
        pass
    if not clean_title:
        clean_title = util.clean_inline(clean_summary[:120], 120) or ext_id or "Untitled"
    if not ext_id:
        basis = clean_url or clean_title
        ext_id = hashlib.sha1(basis.encode("utf-8", "replace")).hexdigest()[:20]
    clean_author = util.clean_inline(author, 120)
    tag_list = util.norm_tags(tags, limit=12)
    metrics_clean: dict[str, Any] = {}
    if isinstance(metrics, dict):
        for idx, (key, value) in enumerate(metrics.items()):
            if idx >= 12:
                break
            if not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", str(key)):
                continue
            if isinstance(value, bool) or value is None:
                continue
            if isinstance(value, (int, float)):
                if value == value and value not in (float("inf"), float("-inf")):
                    metrics_clean[str(key)] = int(value) if isinstance(value, float) and value.is_integer() else value
            elif isinstance(value, str):
                v = util.clean_inline(value, 40)
                if v:
                    metrics_clean[str(key)] = v
    return {
        "source": source,
        "external_id": ext_id,
        "url": clean_url,
        "title": clean_title,
        "summary": clean_summary,
        "text": clean_text,
        "author": clean_author,
        "published_at": util.norm_iso(published_at),
        "updated_at": util.norm_iso(updated_at),
        "tags": tag_list,
        "metrics": metrics_clean,
        "meta": _clean_json(meta) if isinstance(meta, dict) else {},
        "crawled_at": util.norm_iso(crawled_at) or util.iso_now(),
    }


def validate_record(record: dict) -> bool:
    if not isinstance(record, dict):
        return False
    for field in ("source", "external_id", "title"):
        if not isinstance(record.get(field), str) or not record[field]:
            return False
    for field in ("url", "summary", "text", "author", "published_at", "updated_at", "crawled_at"):
        if not isinstance(record.get(field, ""), str):
            return False
    if not isinstance(record.get("tags", []), list):
        return False
    if not isinstance(record.get("metrics", {}), dict) or not isinstance(record.get("meta", {}), dict):
        return False
    return True


def dedupe_records(records: list[dict], limit: int | None = None) -> list[dict]:
    """Dedupe by (source, external_id) keeping the first (best) occurrence."""
    seen: set[tuple[str, str]] = set()
    out: list[dict] = []
    for record in records:
        if not validate_record(record):
            continue
        key = (record["source"], record["external_id"].lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(record)
        if limit is not None and len(out) >= limit:
            break
    return out


def export_line(record: dict) -> str:
    return json.dumps(record, ensure_ascii=False, separators=(",", ":"))
