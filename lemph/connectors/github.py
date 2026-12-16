"""GitHub connector — popular repositories via the public Search API + READMEs."""

from __future__ import annotations

import os
import time

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

SEARCH_API = "https://api.github.com/search/repositories"
RAW_API = "https://raw.githubusercontent.com"
QUERIES = [
    ("top", "stars:>50000"),
    ("ai", "topic:ai stars:>8000"),
    ("llm", "topic:llm stars:>4000"),
    ("web", "topic:react stars:>6000"),
    ("linux", "topic:linux stars:>4000"),
    ("cli", "topic:cli stars:>5000"),
    ("data", "topic:database stars:>4000"),
    ("security", "topic:security stars:>4000"),
]
QUICK_QUERIES = [("top", "stars:>50000"), ("ai", "topic:ai stars:>8000"), ("web", "topic:react stars:>6000")]


def _readme(full_name: str, branch: str) -> str:
    branch_part = http.quote(branch or "main", safe="")
    name_part = http.quote(full_name, safe="/")
    for filename in ("README.md", "readme.md", "README.rst"):
        url = f"{RAW_API}/{name_part}/{branch_part}/{filename}"
        try:
            raw = http.get_text(url, timeout=20, retries=0, max_bytes=120000, accept="text/plain, */*")
            if raw.strip():
                return util.rich_text_to_text(raw, max_chars=18000)
        except Exception:
            continue
    return ""


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SEARCH_API])
    queries = QUICK_QUERIES if quick else QUERIES
    per_page = 30 if quick else 100
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    delay = 0.8 if token else 6.4
    repos: dict[str, dict] = {}
    for idx, (label, query) in enumerate(queries):
        if idx > 0:
            time.sleep(delay)
        params = {"q": query, "sort": "stars", "order": "desc", "per_page": str(per_page), "page": "1"}
        try:
            data = http.get_json(http.with_query(SEARCH_API, params), headers=headers, timeout=35, retries=1)
        except Exception as exc:
            result.errors.append(f"{label}: {str(exc)[:120]}")
            continue
        for item in data.get("items") or []:
            full_name = item.get("full_name") or ""
            if not full_name or item.get("disabled"):
                continue
            repos.setdefault(full_name, {**item, "_query_label": label})
    ordered = sorted(repos.values(), key=lambda r: int(r.get("stargazers_count") or 0), reverse=True)
    readme_targets = [
        (r["full_name"], r.get("default_branch") or "main")
        for r in ordered[: (12 if quick else 200)]
    ]
    readmes, errors = safe_parallel(lambda item: _readme(*item), readme_targets, workers=8)
    for err in errors[:5]:
        result.errors.append(f"readme: {err[:120]}")
    readme_by_name = {target[0]: text for target, text in zip(readme_targets, readmes) if text}
    for repo in ordered:
        full_name = repo["full_name"]
        owner = (repo.get("owner") or {}).get("login") or full_name.split("/", 1)[0]
        description = util.clean_inline(repo.get("description") or "", 380)
        topics = [str(t) for t in (repo.get("topics") or []) if str(t).strip()]
        language = repo.get("language") or ""
        license_info = repo.get("license") or {}
        license_name = license_info.get("spdx_id") or license_info.get("name") or ""
        stars = int(repo.get("stargazers_count") or 0)
        forks = int(repo.get("forks_count") or 0)
        readme_text = readme_by_name.get(full_name) or ""
        text_bits = []
        if description:
            text_bits.append(description)
        if topics:
            text_bits.append("Topics: " + ", ".join(topics))
        if language:
            text_bits.append(f"Language: {language}")
        if readme_text:
            text_bits.append(readme_text)
        summary = description or f"Open-source {language or 'software'} repository on GitHub."
        tags = [*topics[:8], language, "github", "open-source"]
        meta = {
            "repoId": repo.get("id"),
            "owner": owner,
            "language": language,
            "license": license_name,
            "homepage": repo.get("homepage") or "",
            "topics": topics[:12],
            "archived": bool(repo.get("archived")),
            "isFork": bool(repo.get("fork")),
            "openIssues": int(repo.get("open_issues_count") or 0),
            "defaultBranch": repo.get("default_branch") or "",
            "hasReadme": bool(readme_text),
        }
        record = make_record(
            "github",
            full_name,
            full_name,
            repo.get("html_url") or f"https://github.com/{full_name}",
            summary=summary,
            text="\n\n".join(text_bits),
            author=owner,
            published_at=repo.get("created_at") or "",
            updated_at=repo.get("pushed_at") or repo.get("updated_at") or "",
            tags=tags,
            metrics={"stars": stars, "forks": forks},
            meta=meta,
        )
        result.records.append(record)
    result.endpoints.append(RAW_API)
    return result
