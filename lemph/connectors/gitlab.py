"""GitLab connector — most-starred public projects from the GitLab API."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult

API = "https://gitlab.com/api/v4/projects"


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    per_page = 40 if quick else 100
    params = {
        "order_by": "star_count", "sort": "desc", "per_page": str(per_page), "page": "1",
        "simple": "false", "stats": "false",
    }
    url = http.with_query(API, params)
    result = ConnectorResult(endpoints=[url])
    data = http.get_json(url, timeout=30, retries=2, ua=http.BROWSER_UA)
    if not isinstance(data, list):
        raise RuntimeError("GitLab API returned an unexpected payload.")
    for item in data:
        if not isinstance(item, dict):
            continue
        project_id = item.get("id")
        title = util.clean_plain(item.get("path_with_namespace") or item.get("name") or "", max_chars=220, unescape=True)
        web_url = item.get("web_url") or ""
        if not project_id or not title or not str(web_url).startswith("https://"):
            continue
        description = util.clean_plain(item.get("description") or "", max_chars=3000, unescape=False)
        topics = [str(t) for t in (item.get("topics") or []) if str(t).strip()]
        namespace = item.get("namespace") if isinstance(item.get("namespace"), dict) else {}
        author = util.clean_inline(namespace.get("name") or namespace.get("path") or "", 160)
        stars = int(item.get("star_count") or 0)
        forks = int(item.get("forks_count") or 0)
        summary = description or f"Public GitLab repository {title} with {stars:,} stars."
        text_bits = [description] if description else []
        if topics:
            text_bits.append("Topics: " + ", ".join(topics))
        text_bits.append(f"Stars: {stars:,} · Forks: {forks:,} · Default branch: {item.get('default_branch') or 'main'}")
        meta = {
            "thumbnail": item.get("avatar_url") or "",
            "topics": topics[:10],
            "stars": stars,
            "forks": forks,
            "defaultBranch": item.get("default_branch") or "main",
            "site": "gitlab.com",
        }
        result.records.append(make_record(
            "gitlab",
            str(project_id),
            title,
            str(web_url).strip(),
            summary=util.clean_plain(summary, max_chars=460, unescape=False),
            text=util.clean_plain("\n\n".join(text_bits), max_chars=8000, unescape=False),
            author=author,
            published_at=item.get("created_at") or "",
            updated_at=item.get("last_activity_at") or "",
            tags=[*topics[:8], "gitlab", "repository"],
            metrics={"stars": stars, "forks": forks},
            meta=meta,
        ))
    result.records.sort(key=lambda r: int((r.get("metrics") or {}).get("stars") or 0), reverse=True)
    return result
