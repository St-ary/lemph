"""PyPI connector — top packages by downloads with descriptions."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

TOP_LIST = "https://hugovk.github.io/top-pypi-packages/top-pypi-packages.min.json"
PYPI_JSON = "https://pypi.org/pypi/{name}/json"
EXTRA_PACKAGES = [
    "openai", "anthropic", "transformers", "torch", "langchain", "llama-index",
    "fastapi", "django", "flask", "pydantic", "httpx", "ruff", "uv", "gradio",
    "streamlit", "sentence-transformers", "mcp", "playwright", "polars", "duckdb",
]
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


def _fetch_package(entry: dict) -> dict | None:
    name = entry["project"]
    # Some popular packages (boto3/botocore and friends) have release metadata
    # larger than 5 MB; keep a generous cap so the JSON is never truncated.
    data = http.get_json(PYPI_JSON.format(name=http.quote(name)), timeout=35, retries=2, max_bytes=30_000_000)
    info = data.get("info") or {}
    canonical = info.get("name") or name
    if not SAFE_NAME.match(canonical):
        return None
    description_raw = info.get("description") or ""
    text = util.rich_text_to_text(description_raw, max_chars=24000)
    summary_short = util.clean_inline(info.get("summary") or "", 380)
    summary = summary_short or util.first_meaningful_paragraph(text, 340) or f"Python package {canonical} on PyPI."
    project_urls = info.get("project_urls") or {}
    if not isinstance(project_urls, dict):
        project_urls = {}
    links = {str(k): str(v) for k, v in project_urls.items() if v}
    preferred = ""
    for key in ("Homepage", "Home", "Source", "Source Code", "Repository", "Code", "Documentation", "Docs"):
        for k, v in links.items():
            if k.lower() == key.lower():
                preferred = v
                break
        if preferred:
            break
    if not preferred and links:
        preferred = next(iter(links.values()))
    url = preferred if preferred.startswith("http") else f"https://pypi.org/project/{canonical}/"
    # Latest release upload time.
    latest_upload = ""
    for item in data.get("urls") or []:
        value = item.get("upload_time_iso_8601") or item.get("upload_time") or ""
        if value and (not latest_upload or value > latest_upload):
            latest_upload = value
    author = util.clean_inline(info.get("author") or info.get("author_email") or "", 120)
    keywords_raw = info.get("keywords") or ""
    if isinstance(keywords_raw, list):
        keywords = [str(k) for k in keywords_raw]
    else:
        keywords = re.split(r"[,;\s]+", str(keywords_raw))
    tags = [k for k in keywords if k and len(k) <= 32][:7]
    for classifier in info.get("classifiers") or []:
        if not isinstance(classifier, str) or not classifier.startswith("Topic ::"):
            continue
        leaf = classifier.split("::")[-1].strip()
        if leaf:
            tags.append(leaf)
    tags.extend(["pypi", "python"])
    text_bits = []
    if summary_short:
        text_bits.append(summary_short)
    if text:
        text_bits.append(text)
    if links:
        text_bits.append("Links: " + " · ".join(f"{k}: {v}" for k, v in list(links.items())[:8]))
    meta = {
        "version": info.get("version") or "",
        "requiresPython": info.get("requires_python") or "",
        "license": util.clean_inline(info.get("license") or "", 120),
        "downloads": int(entry.get("download_count") or 0),
        "links": dict(list(links.items())[:10]),
        "descriptionType": info.get("description_content_type") or "",
        "author": author,
    }
    return make_record(
        "pypi",
        canonical,
        canonical,
        url,
        summary=summary,
        text="\n\n".join(b for b in text_bits if b),
        author=author,
        published_at=latest_upload,
        updated_at=latest_upload,
        tags=tags,
        metrics={"downloads": int(entry.get("download_count") or 0)},
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[TOP_LIST, PYPI_JSON])
    try:
        top = http.get_json(TOP_LIST, timeout=40, retries=2)
    except Exception as exc:
        raise RuntimeError(f"PyPI top list failed: {str(exc)[:150]}") from exc
    rows = [r for r in (top.get("rows") or []) if isinstance(r, dict) and r.get("project")]
    top_n = 40 if quick else 230
    entries: list[dict] = []
    seen: set[str] = set()
    for row in rows[:top_n]:
        name = row["project"]
        if name.lower() in seen or not SAFE_NAME.match(name):
            continue
        seen.add(name.lower())
        entries.append({"project": name, "download_count": int(row.get("download_count") or 0)})
    if not quick:
        for name in EXTRA_PACKAGES:
            if name.lower() not in seen:
                seen.add(name.lower())
                entries.append({"project": name, "download_count": 0})
    responses, errors = safe_parallel(entries, _fetch_package, workers=8)
    for err in errors[:8]:
        result.errors.append(f"package: {err[:130]}")
    valid = [record for record in responses if record]
    # Keep registry order (popularity); extras with zero downloads naturally trail.
    result.records.extend(valid)
    return result
