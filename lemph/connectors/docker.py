"""Docker Hub connector — popular official and community images."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

SEARCH_API = "https://hub.docker.com/v2/search/repositories/"
DETAIL_API = "https://hub.docker.com/v2/repositories/"
QUERIES = [
    "nginx", "postgres", "redis", "python", "node", "ubuntu", "alpine", "mysql",
    "mongodb", "prometheus", "grafana", "traefik", "rag", "llm", "database",
    "monitoring", "security", "devops", "web server", "vector database",
]
OFFICIAL_NAMES = [
    "nginx", "postgres", "redis", "python", "node", "ubuntu", "alpine", "mysql",
    "mongo", "mariadb", "httpd", "debian", "busybox", "hello-world", "golang",
    "rust", "openjdk", "php", "ruby", "perl", "bash", "buildpack-deps", "traefik",
    "registry", "rabbitmq", "memcached", "elasticsearch", "logstash", "kibana",
    "influxdb", "cassandra", "couchdb", "neo4j", "vault", "consul",
    "haproxy", "caddy",
]


def _detail(full_name: str) -> dict:
    return http.get_json(f"{DETAIL_API}{http.quote(full_name, safe='/')}/", timeout=25, retries=1)


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[SEARCH_API, DETAIL_API])
    candidates: dict[str, dict] = {}
    queries = ["nginx", "postgres", "redis", "python"] if quick else QUERIES
    for query in queries:
        params = {"query": query, "page_size": "100"}
        try:
            data = http.get_json(http.with_query(SEARCH_API, params), timeout=35, retries=2)
        except Exception as exc:
            result.errors.append(f"{query}: {str(exc)[:120]}")
            continue
        for item in data.get("results") or []:
            name = item.get("repo_name") or ""
            if not sys_ok(name):
                continue
            if not (item.get("is_official") or int(item.get("star_count") or 0) >= 12 or int(item.get("pull_count") or 0) >= 1_000_000):
                continue
            candidates.setdefault(name, item)
        if len(candidates) > 900:
            break
    # Always include the official library names (if search misses any).
    if not quick:
        for name in OFFICIAL_NAMES:
            if name not in candidates:
                candidates[name] = {
                    "repo_name": name, "short_description": "", "star_count": 0,
                    "pull_count": 0, "repo_owner": "", "is_official": True, "is_automated": False,
                }
    items = sorted(
        candidates.values(),
        key=lambda x: (1 if x.get("is_official") else 0, int(x.get("pull_count") or 0), int(x.get("star_count") or 0)),
        reverse=True,
    )
    max_items = 60 if quick else 340
    items = items[:max_items]
    detail_targets = []
    for item in items[: (12 if quick else 85)]:
        name = item["repo_name"]
        if "/" not in name and name not in ("library",):
            detail_targets.append("library/" + name)
        else:
            detail_targets.append(name)
    details_list, errors = safe_parallel(detail_targets, _detail, workers=5)
    for err in errors[:5]:
        result.errors.append(f"detail: {err[:120]}")
    details: dict[str, dict] = {}
    for full_name, data in zip(detail_targets, details_list):
        if isinstance(data, dict):
            details[full_name] = data
    for item in items:
        name = item["repo_name"]
        full_name = name if "/" in name else "library/" + name
        detail = details.get(full_name) or {}
        merged = {**item, **{k: v for k, v in detail.items() if v not in (None, "")}}
        owner = ""
        if "/" in name:
            owner = name.split("/", 1)[0]
        namespace = merged.get("namespace") or ("library" if merged.get("is_official") else owner)
        is_official = bool(merged.get("is_official") or namespace == "library")
        description = util.clean_inline(merged.get("description") or merged.get("short_description") or "", 360)
        full_html = merged.get("full_description") or ""
        full_text = util.rich_text_to_text(full_html, max_chars=20000)
        if not description:
            description = util.first_meaningful_paragraph(full_text, 320)
        pulls = int(merged.get("pull_count") or 0)
        stars = int(merged.get("star_count") or 0)
        tags = ["docker", "container"]
        if is_official:
            tags.append("official")
        if merged.get("is_automated") or merged.get("is_automated_official"):
            tags.append("automated")
        for cat in merged.get("categories") or []:
            if isinstance(cat, dict) and cat.get("name"):
                tags.append(str(cat["name"]).lower())
        text_bits = [description, full_text]
        if merged.get("last_updated"):
            text_bits.append(f"Last updated: {merged['last_updated']}")
        if not description:
            description = f"Container image {name} on Docker Hub."
        meta = {
            "namespace": namespace,
            "isOfficial": is_official,
            "isAutomated": bool(merged.get("is_automated")),
            "lastUpdated": merged.get("last_updated") or "",
            "categories": [c.get("name") for c in (merged.get("categories") or []) if isinstance(c, dict) and c.get("name")][:8],
            "pullCount": pulls,
            "starCount": stars,
        }
        record = make_record(
            "docker",
            name,
            name,
            f"https://hub.docker.com/r/{name}",
            summary=description,
            text="\n\n".join(b for b in text_bits if b),
            author=namespace if namespace and namespace != "library" else "Docker Official Images",
            updated_at=merged.get("last_updated") or "",
            tags=tags[:12],
            metrics={"pulls": pulls, "stars": stars},
            meta=meta,
        )
        result.records.append(record)
    return result


def sys_ok(name: str) -> bool:
    return bool(name) and all(c.isalnum() or c in "._/-" for c in name)
