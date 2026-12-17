"""Lemph Engine HTTP server and JSON API (stdlib only)."""

from __future__ import annotations

import base64
import gzip
import hashlib
import html
import json
import mimetypes
import os
import re
import signal
import threading
import time
import traceback
import urllib.parse
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from . import __version__, privsearch, util
from .config import STATIC_DIR, Settings
from .connectors import CATEGORY_ORDER, DEFAULT_SOURCE_ORDER, SOURCES, VIDEO_SOURCE_SLUGS, source_meta
from .extstore import ExtensionStore
from .index import SearchIndex, is_nsfw_query
from .official import find_official
from .pipeline import restore_from_remote
from .releases import update_payload
from .weather import WeatherError, weather_payload

EXAMPLES = [
    "weather London",
    "best laptop",
    "15% of 80",
    "python tutorial",
    "amazon",
    "healthy recipes",
    "walmart",
    "machine learning",
    "space exploration",
    "new movies",
    "cloudflare workers",
    "docker compose",
]

# Result-type tabs, mapped to source groups on the server.
TAB_SOURCES: dict[str, list[str] | None] = {
    "all": None,
    "videos": list(VIDEO_SOURCE_SLUGS),
    "images": None,
}

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".txt": "text/plain; charset=utf-8",
    ".map": "application/json; charset=utf-8",
}

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; "
        "img-src 'self' data: https:; "
        "font-src 'self'; connect-src 'self'; "
        "frame-src https://www.youtube-nocookie.com https://www.youtube.com; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}

DOWNLOADS_DIR = Path(__file__).resolve().parent.parent / "downloads"
DOWNLOAD_ARTIFACTS: dict[str, dict[str, str]] = {
    "windows": {
        "filename": "lemph-browser-windows-x86_64.zip",
        "mime": "application/zip",
        "label": "Windows 64-bit",
    },
    "linux": {
        "filename": "lemph-browser-linux-x86_64",
        "mime": "application/octet-stream",
        "label": "Linux x86_64",
    },
    "android": {
        "filename": "lemph-browser-android-1.4.1.apk",
        "mime": "application/vnd.android.package-archive",
        "label": "Android",
    },
}

DOWNLOAD_SETUPS: dict[str, dict[str, str]] = {
    "windows": {
        "filename": "lemph-browser-setup-windows.exe",
        "mime": "application/octet-stream",
        "label": "Windows setup",
    },
    "linux": {
        "filename": "lemph-browser-setup-linux.sh",
        "mime": "application/octet-stream",
        "label": "Linux setup",
    },
}

SETUP_COMPONENTS: dict[str, tuple[str, ...]] = {
    "windows": (
        "lemph-browser.exe",
        "WebView2Loader.dll",
        "README-Windows.txt",
        "lemph-browser.ico",
    ),
    "linux": (
        "lemph-browser",
        "README-Linux.txt",
        "lemph-browser.png",
        "manifest.txt",
    ),
}


class DownloadStats:
    """Anonymous aggregate download counts persisted as JSON."""

    PLATFORMS = ("windows", "linux", "android")

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self.data = self._load()

    def _default(self) -> dict:
        now = util.iso_now()
        return {
            "version": 1,
            "platforms": {name: 0 for name in self.PLATFORMS},
            "daily": {},
            "lastDownloadAt": "",
            "startedAt": now,
        }

    def _load(self) -> dict:
        data = self._default()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return data
        if not isinstance(raw, dict):
            return data
        platforms = raw.get("platforms") if isinstance(raw.get("platforms"), dict) else {}
        for name in self.PLATFORMS:
            try:
                data["platforms"][name] = max(0, int(platforms.get(name, 0) or 0))
            except (TypeError, ValueError):
                data["platforms"][name] = 0
        daily = raw.get("daily") if isinstance(raw.get("daily"), dict) else {}
        clean_daily: dict[str, dict[str, int]] = {}
        for day, row in daily.items():
            if not isinstance(day, str) or len(day) != 10 or not isinstance(row, dict):
                continue
            clean_daily[day] = {}
            for name in self.PLATFORMS:
                try:
                    clean_daily[day][name] = max(0, int(row.get(name, 0) or 0))
                except (TypeError, ValueError):
                    clean_daily[day][name] = 0
        data["daily"] = clean_daily
        if isinstance(raw.get("lastDownloadAt"), str):
            data["lastDownloadAt"] = raw["lastDownloadAt"][:40]
        if isinstance(raw.get("startedAt"), str) and raw["startedAt"]:
            data["startedAt"] = raw["startedAt"][:40]
        return data

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, self.path)
        except Exception:
            pass

    def record(self, platform: str) -> None:
        if platform not in self.PLATFORMS:
            return
        with self._lock:
            now = util.iso_now()
            day = now[:10]
            self.data["platforms"][platform] = int(self.data["platforms"].get(platform, 0)) + 1
            row = self.data["daily"].setdefault(day, {name: 0 for name in self.PLATFORMS})
            row[platform] = int(row.get(platform, 0)) + 1
            self.data["lastDownloadAt"] = now
            # Keep roughly 60 days of daily analytics.
            try:
                cutoff = (datetime.now(timezone.utc) - timedelta(days=60)).strftime("%Y-%m-%d")
                self.data["daily"] = {k: v for k, v in self.data["daily"].items() if k >= cutoff}
            except Exception:
                pass
            self._save()

    def payload(self) -> dict:
        with self._lock:
            platforms = {name: int(self.data["platforms"].get(name, 0)) for name in self.PLATFORMS}
            daily_src = dict(self.data["daily"])
            last_at = self.data.get("lastDownloadAt", "")
            started = self.data.get("startedAt", "")
        total = sum(platforms.values())
        today = datetime.now(timezone.utc).date()
        daily = []
        for offset in range(6, -1, -1):
            day = (today - timedelta(days=offset)).strftime("%Y-%m-%d")
            row = daily_src.get(day) or {}
            daily.append({
                "date": day,
                "windows": int(row.get("windows", 0) or 0),
                "linux": int(row.get("linux", 0) or 0),
                "android": int(row.get("android", 0) or 0),
                "total": sum(int(row.get(name, 0) or 0) for name in self.PLATFORMS),
            })
        return {
            "total": total,
            "platforms": platforms,
            "daily": daily,
            "lastDownloadAt": last_at,
            "startedAt": started,
            "updatedAt": util.iso_now(),
        }


def log_line(message: str) -> None:
    print(f"{util.iso_now()} {message}", flush=True)


class RateLimiter:
    def __init__(self, limit: int = 240, window: float = 60.0) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._last_sweep = time.monotonic()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        with self._lock:
            if now - self._last_sweep > 120:
                self._last_sweep = now
                for k in [k for k, q in self._hits.items() if not q or now - q[-1] > self.window]:
                    self._hits.pop(k, None)
            bucket = self._hits[key]
            cutoff = now - self.window
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                return False
            bucket.append(now)
            return True


class LemphApp:
    def __init__(self, settings: Settings, *, auto_restore: bool = True) -> None:
        self.settings = settings
        self.settings.ensure_dirs()
        self.index = SearchIndex(settings.db_path)
        self.started_at = util.iso_now()
        self.rate_limiter = RateLimiter(limit=300, window=60.0)
        self.restore_state: dict[str, Any] = {
            "restoring": False, "message": "", "startedAt": "", "finishedAt": "", "error": "",
        }
        self._restore_lock = threading.Lock()
        self.asset_version = self._compute_asset_version()
        self._index_html = self._load_index_html()
        self._opensearch_cache: tuple[str, str] | None = None
        self._static_cache: dict[str, tuple[bytes, str, int]] = {}
        self._static_lock = threading.Lock()
        self._downloads_html = self._load_page_html("downloads.html")
        self._extensions_html = self._load_page_html("extensions.html")
        self.extension_store = ExtensionStore()
        self.download_stats = DownloadStats(settings.data_dir / "downloads_stats.json")
        self.downloads_dir = DOWNLOADS_DIR
        if auto_restore and self.index.total_docs() == 0 and settings.remote_configured and os.environ.get("LEMPH_NO_AUTO_RESTORE") != "1":
            self._start_restore()

    def _compute_asset_version(self) -> str:
        """Fingerprint static assets so CDN/browser caches refresh on every deploy."""
        digest = hashlib.sha1()
        for name in (
            "app.css", "app.js", "theme.js", "favicon.svg", "favicon-16.png", "favicon-32.png",
            "index.html", "downloads.css", "downloads.js", "downloads.html",
            "extensions.css", "extensions.js", "extensions.html", "screenshots.css", "screenshots.html",
        ):
            try:
                stat = (STATIC_DIR / name).stat()
                digest.update(f"{name}:{stat.st_size}:{stat.st_mtime_ns}".encode("ascii"))
            except OSError:
                continue
        return f"{self.settings.engine_version}-{digest.hexdigest()[:8]}"

    def _load_page_html(self, filename: str) -> str:
        path = STATIC_DIR / filename
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError:
            raw = "<!doctype html><title>Lemph</title><h1>Lemph</h1>"
        return raw.replace("{{VERSION}}", self.asset_version)

    def _load_index_html(self) -> str:
        return self._load_page_html("index.html")

    def warm_search_caches(self) -> None:
        """Prebuild the spelling vocabulary and related-search cache after startup."""
        try:
            if self.index.total_docs() == 0:
                return
            self.index.spell_correct("youtube")
            for term in EXAMPLES[:8]:
                try:
                    self.index.related_searches(term)
                except Exception:
                    continue
        except Exception:
            pass

    def downloads_payload(self) -> dict:
        payload = self.download_stats.payload()
        artifacts = {}
        for name, meta in DOWNLOAD_ARTIFACTS.items():
            path = self.downloads_dir / meta["filename"]
            try:
                size = path.stat().st_size
            except OSError:
                size = 0
            setup_meta = DOWNLOAD_SETUPS.get(name)
            setup_size = 0
            if setup_meta:
                try:
                    setup_size = (self.downloads_dir / setup_meta["filename"]).stat().st_size
                except OSError:
                    setup_size = 0
            artifacts[name] = {
                "filename": meta["filename"],
                "label": meta["label"],
                "bytes": size,
                "available": bool(size > 0),
                "setup_filename": setup_meta["filename"] if setup_meta else "",
                "setup_bytes": setup_size,
                "setup_available": bool(setup_size > 0) if setup_meta else False,
            }
        payload["artifacts"] = artifacts
        return payload

    def download_artifact(self, platform: str) -> tuple[bytes, str, str] | None:
        meta = DOWNLOAD_ARTIFACTS.get(platform)
        if not meta:
            return None
        path = self.downloads_dir / meta["filename"]
        try:
            data = path.read_bytes()
        except OSError:
            return None
        if not data:
            return None
        return data, meta["mime"], meta["filename"]

    def setup_artifact(self, platform: str) -> tuple[bytes, str, str] | None:
        meta = DOWNLOAD_SETUPS.get(platform)
        if not meta:
            return None
        path = self.downloads_dir / meta["filename"]
        try:
            data = path.read_bytes()
        except OSError:
            return None
        if not data:
            return None
        return data, meta["mime"], meta["filename"]

    def component_artifact(self, platform: str, name: str) -> tuple[bytes, str, str] | None:
        allowed = SETUP_COMPONENTS.get(platform)
        if not allowed or name not in allowed:
            return None
        path = self.downloads_dir / "components" / platform / name
        try:
            data = path.read_bytes()
        except OSError:
            return None
        if not data:
            return None
        mime = MIME_TYPES.get(Path(name).suffix.lower()) or "application/octet-stream"
        if Path(name).suffix.lower() in (".txt", ".json"):
            mime = MIME_TYPES.get(Path(name).suffix.lower(), mime)
        return data, mime, name

    def _start_restore(self) -> None:
        if not self._restore_lock.acquire(blocking=False):
            return
        self.restore_state.update({"restoring": True, "message": "Restoring the local index from the remote archive…", "startedAt": util.iso_now(), "error": ""})

        def worker() -> None:
            try:
                report = restore_from_remote(self.settings, log=lambda m: log_line(f"restore: {m}"))
                self.restore_state["message"] = f"Restored {report['documents']:,} documents from the archive."
                log_line(f"bootstrap restore complete: {report['documents']} docs in {report['durationMs']} ms")
            except Exception as exc:
                self.restore_state["error"] = str(exc)[:240]
                self.restore_state["message"] = "Archive restore failed; see service logs."
                log_line(f"bootstrap restore failed: {str(exc)[:240]}")
            finally:
                self.restore_state["restoring"] = False
                self.restore_state["finishedAt"] = util.iso_now()
                try:
                    self._restore_lock.release()
                except RuntimeError:
                    pass

        threading.Thread(target=worker, daemon=True, name="lemph-restore").start()

    # -- payload builders ------------------------------------------------
    def _cached_catalog(self) -> dict | None:
        try:
            return json.loads((self.settings.cache_dir / "catalog.json").read_text(encoding="utf-8"))
        except Exception:
            return None

    def stats_payload(self) -> dict:
        """Public-safe index statistics.

        No storage backend details, filesystem paths, archive layout, database
        sizes, hostnames, or crawl notes are exposed here — only what the UI
        needs to render the shelf, results, and the Index page.
        """
        stats = self.index.stats()
        rows = {row["slug"]: row for row in self.index.source_rows()}
        catalog = self._cached_catalog() or {}
        sources_payload = []
        order = list(DEFAULT_SOURCE_ORDER) + [slug for slug in rows if slug not in SOURCES]
        for slug in order:
            info = SOURCES.get(slug)
            row = rows.get(slug)
            if not info and not row:
                continue
            base = source_meta(slug) if info else {
                "slug": slug, "name": (row or {}).get("name") or slug, "category": (row or {}).get("category") or "",
                "description": (row or {}).get("description") or "", "homepage": (row or {}).get("homepage") or "",
                "docsUrl": (row or {}).get("docsUrl") or "", "icon": (row or {}).get("icon") or "book", "accent": (row or {}).get("accent") or "",
            }
            sources_payload.append({
                **base,
                "records": int((row or {}).get("recordCount") or 0),
                "updatedAt": (row or {}).get("crawledAt") or "",
                "indexed": bool(row and (row.get("recordCount") or 0) > 0),
            })
        last_crawled = stats.get("lastCrawledAt") or ""
        updated_at = catalog.get("generatedAt") or last_crawled
        restoring = bool(self.restore_state.get("restoring"))
        return {
            "engine": "Lemph",
            "version": __version__,
            "generatedAt": util.iso_now(),
            "documents": int(stats.get("documents") or 0),
            "pagesWithText": int(stats.get("pagesWithText") or 0),
            "videos": int(stats.get("videos") or 0),
            "sourcesIndexed": sum(1 for s in sources_payload if s["records"] > 0),
            "sourcesConfigured": len(DEFAULT_SOURCE_ORDER),
            "categories": CATEGORY_ORDER,
            "sources": sources_payload,
            "updatedAt": updated_at,
            "examples": EXAMPLES,
            "restoring": restoring,
            "restoringMessage": "The search index is being rebuilt. Results will appear in a moment." if restoring else "",
        }

    @staticmethod
    def _official_search_result(entry: dict, query: str, source_names: dict[str, str]) -> dict:
        description = util.clean_inline(entry.get("description") or "", 480)
        words = [w for w in re.findall(r"[A-Za-z0-9]+", query) if len(w) >= 2]
        snippet = ""
        if description:
            pattern = None
            if words:
                pattern = re.compile("(" + "|".join(re.escape(w) for w in sorted(set(words), key=len, reverse=True)) + ")", re.I)
            pieces = []
            last = 0
            if pattern is not None:
                for match in pattern.finditer(description):
                    pieces.append(html.escape(description[last:match.start()], quote=False))
                    pieces.append("<mark>" + html.escape(match.group(0), quote=False) + "</mark>")
                    last = match.end()
            pieces.append(html.escape(description[last:], quote=False))
            snippet = "".join(pieces)
        return {
            "id": None,
            "source": entry["source"],
            "sourceName": entry.get("sourceName") or source_names.get(entry["source"], entry["source"]),
            "title": entry["title"],
            "url": entry["url"],
            "author": "",
            "publishedAt": "",
            "updatedAt": "",
            "tags": [],
            "metrics": {},
            "snippetHtml": snippet,
            "relaxed": False,
            "official": True,
            "sitelinks": [{"title": title, "url": url} for title, url in entry.get("sitelinks", [])],
        }

    def _search_core(self, q: str, source: str | None, tab: str, sort: str, page: int, limit: int) -> dict:
        tab_sources = TAB_SOURCES.get(tab)
        include_nsfw = is_nsfw_query(q)
        image_only = tab == "images"
        source_names = {slug: info.name for slug, info in SOURCES.items()}
        official = find_official(q) if q and not image_only else None
        if official is not None:
            allowed = [source] if source else tab_sources
            if allowed is not None and official["source"] not in allowed:
                official = None
            src_info = SOURCES.get(official["source"]) if official else None
            if official is not None and not include_nsfw and getattr(src_info, "nsfw", False):
                official = None

        if official is None:
            data = self.index.search(
                q, source=source, sources=tab_sources, tab=tab, sort=sort, page=page, limit=limit,
                image_only=image_only, include_nsfw=include_nsfw,
            )
            for result in data.get("results", []):
                result["sourceName"] = source_names.get(result["source"], result["source"])
            return data

        if page == 0:
            organic_limit = limit - 1
            base = self.index.search(
                q, source=source, sources=tab_sources, tab=tab, sort=sort, page=0, limit=max(1, organic_limit),
                include_nsfw=include_nsfw,
            )
            organic_total = int(base.get("total") or 0)
            organic_results = base.get("results", [])[:organic_limit] if organic_limit > 0 else []
        else:
            offset = page * limit - 1
            base = self.index.search(
                q, source=source, sources=tab_sources, tab=tab, sort=sort, page=page, limit=limit, offset=offset,
                include_nsfw=include_nsfw,
            )
            organic_total = int(base.get("total") or 0)
            organic_results = base.get("results", [])[:limit]

        combined_total = organic_total + 1
        total_pages = (combined_total + limit - 1) // limit if combined_total else 0
        if combined_total and page >= total_pages:
            return self._search_core(q, source, tab, sort, max(0, total_pages - 1), limit)

        facet_map = {f["source"]: int(f["count"]) for f in base.get("facets", [])}
        facet_map[official["source"]] = facet_map.get(official["source"], 0) + 1
        facets = [
            {"source": slug, "count": count}
            for slug, count in sorted(facet_map.items(), key=lambda kv: (-kv[1], kv[0]))
        ]
        results = []
        if page == 0:
            results.append(self._official_search_result(official, q, source_names))
            results.extend(organic_results[: max(0, limit - 1)])
        else:
            results.extend(organic_results[:limit])
        for result in results:
            if not result.get("sourceName"):
                result["sourceName"] = source_names.get(result["source"], result["source"])

        data = dict(base)
        data.update({
            "results": results,
            "total": combined_total,
            "totalPages": total_pages,
            "page": page,
            "facets": facets,
            "tab": tab,
            "source": source,
            "official": True,
        })
        return data

    def search_payload(self, q: str, source: str | None, tab: str, sort: str, page: int, limit: int) -> dict:
        """Search plus spelling correction and related-search suggestions."""
        q_clean = (q or "").strip()
        data = self._search_core(q_clean, source, tab, sort, page, limit)
        if not q_clean:
            data["didYouMean"] = None
            data["correctedQuery"] = None
            data["showingCorrected"] = False
            data["relatedSearches"] = []
            return data
        corrected = self.index.spell_correct(q_clean)
        corrected_changed = bool(corrected and corrected.lower() != q_clean.lower())
        showing_corrected = False
        if corrected_changed and int(data.get("total") or 0) == 0:
            alt = self._search_core(corrected, source, tab, sort, page, limit)
            if int(alt.get("total") or 0) > 0:
                alt["query"] = q_clean
                data = alt
                showing_corrected = True
        related_q = corrected if corrected_changed else q_clean
        official_for_related = find_official(related_q)
        data["didYouMean"] = corrected if corrected_changed else None
        data["correctedQuery"] = corrected if corrected_changed else None
        data["showingCorrected"] = showing_corrected
        data["relatedSearches"] = self.index.related_searches(
            related_q,
            include_nsfw=is_nsfw_query(q_clean) or is_nsfw_query(related_q),
            official_entry=official_for_related,
            limit=8,
        )
        return data

    def doc_payload(self, doc_id: int) -> dict | None:
        doc = self.index.get_doc(doc_id)
        if doc is None:
            return None
        info = source_meta(doc["source"])
        if not info:
            rows = {r["slug"]: r for r in self.index.source_rows()}
            row = rows.get(doc["source"]) or {}
            info = {"slug": doc["source"], "name": row.get("name") or doc["source"], "category": row.get("category") or "", "homepage": row.get("homepage") or "", "icon": row.get("icon") or "book", "description": row.get("description") or "", "docsUrl": row.get("docsUrl") or "", "accent": row.get("accent") or ""}
        return {"doc": doc, "source": info}

    def opensearch_xml(self) -> str:
        base = (self.settings.public_url or "https://lemph.stary.lol").rstrip("/")
        icon16 = f"{base}/static/favicon-16.png"
        icon32 = f"{base}/static/favicon-32.png"
        search_url = f"{base}/search?q={{searchTerms}}"
        suggest_url = f"{base}/api/suggest/opensearch?q={{searchTerms}}"
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/" xmlns:moz="http://www.mozilla.org/2006/browser/search/">
  <ShortName>Lemph</ShortName>
  <Description>Search docs, code, packages, videos, and discussions with Lemph</Description>
  <InputEncoding>UTF-8</InputEncoding>
  <OutputEncoding>UTF-8</OutputEncoding>
  <Image width="16" height="16" type="image/png">{_xml_escape(icon16)}</Image>
  <Image width="32" height="32" type="image/png">{_xml_escape(icon32)}</Image>
  <Url type="text/html" method="get" template="{_xml_escape(search_url)}"/>
  <Url type="application/x-suggestions+json" method="get" template="{_xml_escape(suggest_url)}"/>
  <moz:SearchForm>{_xml_escape(base)}/</moz:SearchForm>
</OpenSearchDescription>
"""

    def opensearch_suggestions(self, q: str, include_nsfw: bool = False) -> list:
        """OpenSearch Suggestions 1.1 payload: [query, titles, descriptions, urls]."""
        query_text = (q or "").strip()
        base = (self.settings.public_url or "https://lemph.stary.lol").rstrip("/")
        if not query_text:
            return [query_text, [], [], []]
        source_names = {slug: info.name for slug, info in SOURCES.items()}
        titles: list[str] = []
        descriptions: list[str] = []
        urls: list[str] = []
        seen: set[str] = set()
        for item in self.index.suggest(query_text, limit=7, include_nsfw=include_nsfw):
            title = str(item.get("title") or "").strip()
            if not title or title in seen:
                continue
            seen.add(title)
            titles.append(title)
            descriptions.append(source_names.get(item.get("source"), item.get("source") or "Lemph"))
            urls.append(f"{base}/search?q={urllib.parse.quote_plus(title)}")
        return [query_text, titles, descriptions, urls]

    def static_file(self, rel_path: str) -> tuple[bytes, str, int] | None:
        """Return (body, content_type, mtime_ns) for a safe static file path."""
        rel_path = rel_path.lstrip("/")
        if not rel_path or ".." in Path(rel_path).parts or "\x00" in rel_path:
            return None
        base = STATIC_DIR.resolve()
        try:
            target = (base / rel_path).resolve()
            target.relative_to(base)
        except Exception:
            return None
        if not target.is_file():
            return None
        key = str(target)
        try:
            stat = target.stat()
        except OSError:
            return None
        with self._static_lock:
            cached = self._static_cache.get(key)
            if cached and cached[2] == stat.st_mtime_ns:
                return cached
        try:
            data = target.read_bytes()
        except OSError:
            return None
        mime = MIME_TYPES.get(target.suffix.lower()) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        entry = (data, mime, stat.st_mtime_ns)
        with self._static_lock:
            self._static_cache[key] = entry
        return entry


def _xml_escape(value: str) -> str:
    return (value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


class LemphHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128

    def __init__(self, server_address, handler_class, app: LemphApp):
        self.app = app
        super().__init__(server_address, handler_class)


class LemphHandler(BaseHTTPRequestHandler):
    server_version = "Lemph"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    server: LemphHTTPServer

    # -- plumbing --------------------------------------------------------
    def version_string(self) -> str:
        return "Lemph"

    def log_message(self, fmt: str, *args: Any) -> None:
        try:
            log_line(f"{self._client_ip()} {fmt % args}")
        except Exception:
            pass

    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        try:
            path = urllib.parse.urlsplit(getattr(self, "path", "")).path
            if path == "/api/search/private":
                log_line(f'{self._client_ip()} "private search request" {code} {size}')
                return
        except Exception:
            pass
        super().log_request(code=code, size=size)

    def _client_ip(self) -> str:
        peer = self.client_address[0] if self.client_address else ""
        if peer in ("127.0.0.1", "::1"):
            cf = self.headers.get("CF-Connecting-IP")
            if cf:
                return cf.strip()[:64]
            real = self.headers.get("X-Real-IP")
            if real:
                return real.strip()[:64]
        return peer

    def _send(self, status: int, body: bytes, content_type: str, *, cache_control: str = "no-store", extra: dict[str, str] | None = None, compress: bool = True, vary_encoding: bool = True) -> None:
        headers = dict(SECURITY_HEADERS)
        if extra:
            headers.update(extra)
        headers["Content-Type"] = content_type
        headers["Cache-Control"] = cache_control
        if vary_encoding and compress and content_type.split(";")[0].strip() in (
            "text/html", "text/css", "text/javascript", "text/plain", "application/json", "image/svg+xml", "application/xml", "application/opensearchdescription+xml",
        ):
            headers["Vary"] = "Accept-Encoding"
            if len(body) >= 700 and "gzip" in self.headers.get("Accept-Encoding", "").lower():
                body = gzip.compress(body, compresslevel=6)
                headers["Content-Encoding"] = "gzip"
        headers["Content-Length"] = str(len(body))
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        if getattr(self, "_head_only", False):
            return
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, status: int, payload: Any, *, extra: dict[str, str] | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send(status, body, "application/json; charset=utf-8", extra=extra)

    def _json_error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    # -- methods ---------------------------------------------------------
    def do_HEAD(self) -> None:
        self._head_only = True
        try:
            self.do_GET()
        finally:
            self._head_only = False

    def do_GET(self) -> None:
        try:
            self._route()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            log_line(f"handler error: {type(exc).__name__}: {str(exc)[:200]}")
            try:
                traceback.print_exc()
            except Exception:
                pass
            try:
                if urlsplit_path(self.path).startswith("/api/"):
                    self._json_error(500, "Internal server error.")
                else:
                    self._send(500, b"Internal server error.", "text/plain; charset=utf-8")
            except Exception:
                pass

    def do_POST(self) -> None:
        try:
            self._route_post()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            log_line(f"private search handler error: {type(exc).__name__}")
            try:
                self._json_error(500, "Internal server error.")
            except Exception:
                pass

    def _route_post(self) -> None:
        app = self.server.app
        split = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(split.path)
        if path != "/api/search/private":
            self._json_error(404, "Not found.")
            return
        if not app.rate_limiter.allow(self._client_ip()):
            self._json(429, {"error": "Too many requests. Slow down for a moment."}, extra={"Retry-After": "60"})
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = 0
        if length <= 0 or length > 16384:
            self._json_error(400, "Invalid encrypted search request.")
            return
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            self._json_error(400, "Invalid encrypted search request.")
            return
        payload = body.get("payload") if isinstance(body, dict) else None
        self._private_search(payload)

    def _private_search(self, payload: Any) -> None:
        app = self.server.app
        if not isinstance(payload, str):
            self._json_error(400, "Invalid encrypted search request.")
            return
        try:
            data = privsearch.decrypt_search_payload(app.settings.data_dir, payload)
        except ValueError:
            self._json_error(400, "Could not decrypt private search request.")
            return
        q = str(data.get("q") or "").strip()
        if len(q) > 200:
            self._json_error(400, "Query is too long (200 characters max).")
            return
        source = str(data.get("source") or "").strip() or None
        if source and source not in SOURCES:
            self._json_error(400, "Unknown source filter.")
            return
        tab = str(data.get("tab") or "all").strip().lower() or "all"
        if tab not in TAB_SOURCES:
            self._json_error(400, "Unknown result tab.")
            return
        sort = str(data.get("sort") or "relevance").strip().lower()
        if sort not in ("relevance", "recent"):
            sort = "relevance"
        try:
            page = int(data.get("page") or 0)
            limit = int(data.get("limit") or 10)
        except (TypeError, ValueError):
            self._json_error(400, "Invalid page or limit.")
            return
        if page < 0 or page > 500 or limit < 1 or limit > 20:
            self._json_error(400, "Invalid page or limit.")
            return
        self._json(200, app.search_payload(q, source, tab, sort, page, limit))

    def _route(self) -> None:
        app = self.server.app
        split = urllib.parse.urlsplit(self.path)
        path = urllib.parse.unquote(split.path)
        query = urllib.parse.parse_qs(split.query, keep_blank_values=True)

        if path.startswith("/api/"):
            if not app.rate_limiter.allow(self._client_ip()):
                self._json(429, {"error": "Too many requests. Slow down for a moment."}, extra={"Retry-After": "60"})
                return
            self._api(path, query)
            return

        if path in ("/", "/search", "/browser"):
            html = app._index_html.encode("utf-8")
            self._send(200, html, "text/html; charset=utf-8", cache_control="no-cache")
            return

        if path == "/index":
            self._send(302, b"", "text/plain; charset=utf-8", extra={"Location": "/"}, compress=False, vary_encoding=False)
            return

        if path == "/downloads":
            html = app._downloads_html.encode("utf-8")
            self._send(200, html, "text/html; charset=utf-8", cache_control="no-cache")
            return

        if path == "/extensions":
            html = app._extensions_html.encode("utf-8")
            self._send(200, html, "text/html; charset=utf-8", cache_control="no-cache")
            return

        if path.startswith("/downloads/components/"):
            parts = path[len("/downloads/components/"):].strip("/").split("/")
            if len(parts) == 2:
                platform, name = parts[0].lower(), parts[1]
                entry = app.component_artifact(platform, name)
                if entry is not None:
                    data, mime, filename = entry
                    self._send(
                        200, data, mime,
                        cache_control="no-cache",
                        extra={"Content-Disposition": f'attachment; filename="{filename}"'},
                        compress=False,
                        vary_encoding=False,
                    )
                    return
            self._send(404, b"Download component not found.", "text/plain; charset=utf-8")
            return

        if path.startswith("/downloads/setup/"):
            platform = path[len("/downloads/setup/"):].strip("/").lower()
            entry = app.setup_artifact(platform)
            if entry is None:
                self._send(404, b"Setup file not found.", "text/plain; charset=utf-8")
                return
            data, mime, filename = entry
            if not getattr(self, "_head_only", False):
                app.download_stats.record(platform)
            self._send(
                200, data, mime,
                cache_control="no-cache",
                extra={"Content-Disposition": f'attachment; filename="{filename}"'},
                compress=False,
                vary_encoding=False,
            )
            return

        if path.startswith("/downloads/"):
            platform = path[len("/downloads/"):].strip("/").lower()
            entry = app.download_artifact(platform)
            if entry is None:
                self._send(404, b"Download not found.", "text/plain; charset=utf-8")
                return
            data, mime, filename = entry
            if not getattr(self, "_head_only", False):
                app.download_stats.record(platform)
            self._send(
                200, data, mime,
                cache_control="no-cache",
                extra={"Content-Disposition": f'attachment; filename="{filename}"'},
                compress=False,
                vary_encoding=False,
            )
            return

        if path == "/robots.txt":
            body = b"User-agent: *\nAllow: /\nDisallow: /api/\n"
            self._send(200, body, "text/plain; charset=utf-8", cache_control="public, max-age=3600")
            return

        if path == "/screenshots":
            entry = app.static_file("screenshots.html")
            if entry:
                self._send(
                    200, entry[0], "text/html; charset=utf-8",
                    cache_control="no-cache",
                    extra={"X-Robots-Tag": "noindex, nofollow"},
                )
                return

        if path == "/opensearch.xml":
            body = app.opensearch_xml().encode("utf-8")
            self._send(200, body, "application/opensearchdescription+xml; charset=utf-8", cache_control="public, max-age=3600")
            return

        if path == "/favicon.ico":
            self._send(302, b"", "text/plain; charset=utf-8", extra={"Location": "/static/favicon.svg"}, compress=False, vary_encoding=False)
            return

        if path.startswith("/static/"):
            rel = path[len("/static/"):]
            entry = app.static_file(rel)
            if entry is None:
                self._send(404, b"Not found.", "text/plain; charset=utf-8")
                return
            data, mime, _mtime = entry
            ext = Path(rel).suffix.lower()
            if ext in (".woff2", ".woff", ".png", ".jpg", ".jpeg", ".webp", ".ico"):
                cache = "public, max-age=604800"
            elif ext in (".css", ".js", ".mjs"):
                cache = "public, max-age=3600"
            else:
                cache = "public, max-age=86400"
            self._send(200, data, mime, cache_control=cache, compress=ext not in (".woff2", ".woff", ".png", ".jpg", ".jpeg", ".webp"))
            return

        if path == "/favicon.svg":
            entry = app.static_file("favicon.svg")
            if entry:
                self._send(200, entry[0], entry[1], cache_control="public, max-age=86400")
                return

        self._not_found(path)

    def _not_found(self, path: str) -> None:
        if path.startswith("/api/"):
            self._json_error(404, "Not found.")
            return
        body = b"<!doctype html><meta charset=utf-8><title>Not found - Lemph</title><h1>404</h1><p>That page is not in the index.</p><p><a href='/'>Back to Lemph</a></p>"
        self._send(404, body, "text/html; charset=utf-8")

    def _int_param(self, query: dict, name: str, default: int, lo: int, hi: int) -> int:
        raw = (query.get(name) or [None])[0]
        if raw is None or raw == "":
            return default
        try:
            value = int(raw)
        except ValueError as exc:
            raise ValueError(f"Invalid {name} parameter.") from exc
        if value < lo or value > hi:
            raise ValueError(f"Parameter {name} must be between {lo} and {hi}.")
        return value

    def _api(self, path: str, query: dict) -> None:
        app = self.server.app
        if path == "/api/health":
            self._json(200, {"ok": True, "engine": "Lemph", "version": __version__, "documents": app.index.total_docs(), "restoring": bool(app.restore_state.get("restoring"))})
            return
        if path == "/api/stats":
            self._json(200, app.stats_payload())
            return
        if path == "/api/private/key":
            try:
                jwk = privsearch.public_key_jwk(app.settings.data_dir)
            except Exception as exc:
                log_line(f"private search key unavailable: {type(exc).__name__}")
                self._json_error(500, "Private search key unavailable.")
                return
            self._json(200, jwk)
            return
        if path == "/api/search/private":
            payload = (query.get("p") or [""])[0]
            self._private_search(payload)
            return
        if path == "/api/search":
            q = (query.get("q") or [""])[0].strip()
            if len(q) > 200:
                self._json_error(400, "Query is too long (200 characters max).")
                return
            source = (query.get("source") or [""])[0].strip() or None
            if source and source not in SOURCES:
                self._json_error(400, "Unknown source filter.")
                return
            tab = (query.get("tab") or ["all"])[0].strip().lower() or "all"
            if tab not in TAB_SOURCES:
                self._json_error(400, "Unknown result tab.")
                return
            sort = (query.get("sort") or ["relevance"])[0].strip().lower()
            if sort not in ("relevance", "recent"):
                sort = "relevance"
            try:
                page = self._int_param(query, "page", 0, 0, 500)
                limit = self._int_param(query, "limit", 10, 1, 20)
            except ValueError as exc:
                self._json_error(400, str(exc))
                return
            data = app.search_payload(q, source, tab, sort, page, limit)
            self._json(200, data)
            return
        if path == "/api/suggest":
            q = (query.get("q") or [""])[0].strip()
            if len(q) > 100:
                self._json_error(400, "Suggestion query is too long.")
                return
            suggestions = app.index.suggest(q, limit=7, include_nsfw=is_nsfw_query(q))
            source_names = {slug: info.name for slug, info in SOURCES.items()}
            for item in suggestions:
                item["sourceName"] = source_names.get(item["source"], item["source"])
            self._json(200, {"suggestions": suggestions})
            return
        if path == "/api/suggest/opensearch":
            q = (query.get("q") or [""])[0].strip()
            if len(q) > 100:
                self._json_error(400, "Suggestion query is too long.")
                return
            payload = app.opensearch_suggestions(q, include_nsfw=is_nsfw_query(q))
            body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self._send(200, body, "application/x-suggestions+json; charset=utf-8", cache_control="public, max-age=60")
            return
        if path == "/api/downloads/stats":
            self._json(200, app.downloads_payload())
            return
        if path == "/api/weather":
            q = (query.get("q") or [""])[0].strip()
            try:
                payload = weather_payload(q)
            except WeatherError as exc:
                self._json_error(exc.status, str(exc))
                return
            self._json(200, payload)
            return
        if path == "/api/app/update":
            version = (query.get("version") or [""])[0].strip()
            platform = (query.get("platform") or [""])[0].strip()
            self._json(200, update_payload(version, platform), extra={"Access-Control-Allow-Origin": "*"})
            return
        if path == "/api/extensions":
            self._json(200, app.extension_store.catalog_payload(), extra={"Access-Control-Allow-Origin": "*"})
            return
        match = re.fullmatch(r"/api/extensions/([a-z0-9-]+)", path)
        if match:
            bundle = app.extension_store.bundle(match.group(1))
            if bundle is None:
                self._json_error(404, "Extension not found.")
                return
            self._json(200, bundle, extra={"Access-Control-Allow-Origin": "*"})
            return
        match = re.fullmatch(r"/api/doc/(\d+)", path)
        if match:
            payload = app.doc_payload(int(match.group(1)))
            if payload is None:
                self._json_error(404, "Document not found.")
                return
            self._json(200, payload)
            return
        self._json_error(404, "Not found.")


def urlsplit_path(raw_path: str) -> str:
    return urllib.parse.urlsplit(raw_path).path


def make_server(settings: Settings, *, host: str | None = None, port: int | None = None, auto_restore: bool = True) -> tuple[LemphHTTPServer, LemphApp]:
    app = LemphApp(settings, auto_restore=auto_restore)
    server = LemphHTTPServer((host if host is not None else settings.host, port if port is not None else settings.port), LemphHandler, app)
    return server, app


def run_server(settings: Settings) -> None:
    server, app = make_server(settings)
    host, port = server.server_address[:2]
    log_line(f"Lemph Engine {__version__} listening on http://{host}:{port} · {app.index.total_docs():,} docs indexed · archive /{settings.remote_root}/")
    if app.restore_state.get("restoring"):
        log_line("local index is empty; restoring from the remote archive in the background")
    threading.Thread(target=app.warm_search_caches, daemon=True, name="lemph-warm-search-caches").start()

    def stop(signum, frame) -> None:  # noqa: ANN001
        threading.Thread(target=server.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
    except Exception:
        pass
    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()
        log_line("Lemph Engine stopped.")


if __name__ == "__main__":
    from .config import load_settings

    run_server(load_settings())
