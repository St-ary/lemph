"""npm registry connector — popular packages with download counts and READMEs."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

SEARCH_API = "https://registry.npmjs.org/-/v1/search"
README_CDN = "https://cdn.jsdelivr.net/npm"
QUERIES = [
    "framework", "react", "typescript", "cli", "ai", "testing", "css",
    "database", "server", "build tool", "graphql", "web",
]


def _readme(name: str) -> str:
    url = f"{README_CDN}/{name}@latest/README.md"
    raw = http.get_text(url, timeout=25, retries=1, max_bytes=140000, accept="text/markdown, text/plain, */*")
    return util.rich_text_to_text(raw, max_chars=18000)


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SEARCH_API])
    queries = ["framework", "react", "typescript", "cli"] if quick else QUERIES
    size = 40 if quick else 100
    packages: dict[str, dict] = {}
    for query in queries:
        try:
            data = http.get_json(http.with_query(SEARCH_API, {"text": query, "size": str(size)}), timeout=35, retries=2)
        except Exception as exc:
            result.errors.append(f"{query}: {str(exc)[:120]}")
            continue
        for obj in data.get("objects") or []:
            pkg = obj.get("package") or {}
            name = pkg.get("name") or ""
            if not name:
                continue
            if name not in packages:
                packages[name] = {
                    "package": pkg,
                    "score": obj.get("score") or {},
                    "downloads": obj.get("downloads") or {},
                    "flags": obj.get("flags") or {},
                    "searchScore": obj.get("searchScore"),
                }
        if len(packages) >= 1200:
            break
    ordered = sorted(
        packages.values(),
        key=lambda x: (int((x.get("downloads") or {}).get("monthly") or 0), float((x.get("score") or {}).get("final") or 0)),
        reverse=True,
    )
    readme_targets = []
    for idx, entry in enumerate(ordered[: (8 if quick else 130)]):
        if idx < 12 or int((entry.get("downloads") or {}).get("monthly") or 0) >= 500_000:
            readme_targets.append(entry["package"]["name"])
    readme_targets = readme_targets[: (8 if quick else 130)]
    readmes, errors = safe_parallel(readme_targets, _readme, workers=8)
    for err in errors[:5]:
        result.errors.append(f"readme: {err[:120]}")
    readme_by_name = {name: text for name, text in zip(readme_targets, readmes) if text}
    for entry in ordered:
        pkg = entry["package"]
        name = pkg.get("name") or ""
        links = pkg.get("links") or {}
        description = util.clean_inline(pkg.get("description") or "", 380)
        keywords = [str(k) for k in (pkg.get("keywords") or []) if str(k).strip()]
        downloads = entry.get("downloads") or {}
        monthly = int(downloads.get("monthly") or 0)
        weekly = int(downloads.get("weekly") or 0)
        score = float((entry.get("score") or {}).get("final") or 0)
        publisher = (pkg.get("publisher") or {}).get("username") or ""
        readme_text = readme_by_name.get(name) or ""
        text_bits = []
        if description:
            text_bits.append(description)
        if keywords:
            text_bits.append("Keywords: " + ", ".join(keywords))
        if readme_text:
            text_bits.append(readme_text)
        summary = description or f"JavaScript package {name} on npm."
        if not description and not readme_text:
            summary = f"JavaScript package {name} on npm."
        tags = [*keywords[:9], "npm", "javascript"]
        meta = {
            "version": pkg.get("version") or "",
            "license": pkg.get("license") or "",
            "publisher": publisher,
            "links": {k: links.get(k) for k in ("npm", "homepage", "repository", "bugs") if links.get(k)},
            "dependents": str(entry.get("dependents") or pkg.get("dependents") or ""),
            "hasReadme": bool(readme_text),
            "date": pkg.get("date") or "",
        }
        record = make_record(
            "npm",
            name,
            name,
            links.get("npm") or f"https://www.npmjs.com/package/{name}",
            summary=summary,
            text="\n\n".join(text_bits),
            author=publisher,
            published_at=pkg.get("date") or "",
            updated_at=pkg.get("date") or "",
            tags=tags,
            metrics={"monthlyDownloads": monthly, "weeklyDownloads": weekly, "score": round(score, 1)},
            meta=meta,
        )
        result.records.append(record)
    return result
