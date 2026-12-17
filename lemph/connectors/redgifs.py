"""RedGifs connector — public GIF/video search API."""

from __future__ import annotations

import time

from .. import http, util
from . import _nsfw
from .base import ConnectorResult

SITE = "RedGifs"
AUTH_URL = "https://api.redgifs.com/v2/auth/temporary"
SEARCH_URL = "https://api.redgifs.com/v2/gifs/search"


def _parse(data: dict, query: str) -> list[dict]:
    records: list[dict] = []
    for gif in data.get("gifs") or []:
        if not isinstance(gif, dict):
            continue
        gid = str(gif.get("id") or "").strip()
        if not gid:
            continue
        urls = gif.get("urls") if isinstance(gif.get("urls"), dict) else {}
        tags = [str(tag) for tag in (gif.get("tags") or []) if tag]
        description = str(gif.get("description") or "").strip()
        author = str(gif.get("userName") or "").strip()
        if description:
            title = description
        elif tags:
            title = " · ".join(tags[:4])
        else:
            title = f"RedGifs clip by {author or 'creator'}"
        link = f"https://www.redgifs.com/watch/{gid}"
        try:
            duration = float(gif.get("duration") or 0)
        except (TypeError, ValueError):
            duration = 0
        record = _nsfw.video_record(
            "redgifs",
            gid,
            title,
            link,
            site=SITE,
            query=query,
            author=author,
            views=int(gif.get("views") or 0),
            duration_seconds=int(round(duration)),
            published_at=str(gif.get("createDate") or ""),
            thumbnail=str(urls.get("thumbnail") or urls.get("poster") or ""),
            tags=tags,
        )
        if record:
            record.setdefault("metrics", {})["likes"] = int(gif.get("likes") or 0)
            records.append(record)
    return records


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[AUTH_URL, SEARCH_URL])
    errors: list[str] = []
    try:
        auth = http.get_json(AUTH_URL, timeout=25, retries=1, ua=http.BROWSER_UA, accept="application/json")
        token = str(auth.get("token") or "") if isinstance(auth, dict) else ""
        if not token:
            raise RuntimeError("temporary token missing")
    except Exception as exc:
        raise RuntimeError(f"RedGifs authentication failed: {str(exc)[:120]}") from exc
    headers = {
        "Authorization": "Bearer " + token,
        "Referer": "https://www.redgifs.com/",
        "Origin": "https://www.redgifs.com",
    }
    for idx, query in enumerate(_nsfw.queries(quick)):
        if idx:
            time.sleep(1.0)
        try:
            url = http.with_query(SEARCH_URL, {"search_text": query, "count": "40", "page": "1"})
            data = http.get_json(url, timeout=30, retries=1, ua=http.BROWSER_UA, accept="application/json", headers=headers)
            result.records.extend(_parse(data if isinstance(data, dict) else {}, query))
        except Exception as exc:
            errors.append(f"{query}: {str(exc)[:120]}")
    return _nsfw.finish(result, errors, limit=limit)
