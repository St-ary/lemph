"""Crawl orchestration, remote archiving, catalog publishing, and restore."""

from __future__ import annotations

import fcntl
import gzip
import json
import os
import secrets
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

from . import __version__, util
from .config import SCHEMA_VERSION, Settings
from .connectors import DEFAULT_SOURCE_ORDER, SOURCES, manifest_source_fields, run_connector, source_meta
from .index import SearchIndex
from .normalize import export_line, validate_record
from .storage import RemoteArchive, RemoteNotFound, StorageError

Log = Callable[[str], None]


def human_bytes(value: int | float) -> str:
    size = float(value or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def new_run_id() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + secrets.token_hex(3)


@contextmanager
def archive_lock(settings: Settings) -> Iterator[None]:
    settings.ensure_dirs()
    lock_path = settings.data_dir / "lemph.lock"
    handle = lock_path.open("a+")
    try:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another Lemph archive operation (crawl or restore) is already running.") from exc
        yield
    finally:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        handle.close()


README_TEXT = """# Lemph Engine — remote archive

This remote shelf is the copy of record for **Lemph Engine** crawled documents and
their metadata. The public site searches a local SQLite FTS5 index that can be
rebuilt from this archive at any time.

## Layout

```
/
  README.md                     this file
  catalog.json                  global metadata: sources, counts, bytes, timestamps
  metadata/schema.json          record + manifest schema description
  index/lemph-index.json        metadata describing the last local index build
  sources/<source>/
    manifest.json               per-source metadata (count, SHA-256, crawl time, endpoints, errors)
    records.jsonl.gz            normalized crawled records, one JSON object per line (gzip)
```

## Source manifest

Each `sources/<source>/manifest.json` records the source identity, run id,
crawl timestamp, record count, gzip size, uncompressed byte count, SHA-256 of
`records.jsonl.gz`, request endpoints, and any non-fatal errors. A source is only
published after its data shard is uploaded and size-verified.

## Records

Every record in `records.jsonl.gz` has: `source`, `external_id`, `url`, `title`,
`summary`, `text`, `author`, `published_at`, `updated_at`, `tags`, `metrics`,
`meta`, and `crawled_at`.

## Restore

From the Lemph Engine host:

```bash
python3 -m lemph restore --force
```

The command reads `catalog.json`, downloads each source's manifest and
`records.jsonl.gz`, verifies the checksum, and rebuilds the local search index.
No credentials are stored in this archive.
"""

SCHEMA_DOC = {
    "schema": SCHEMA_VERSION,
    "engine": "Lemph Engine",
    "engineVersion": __version__,
    "archiveRoot": "/lemph",
    "recordSchema": "lemph.record.v1",
    "record": {
        "required": ["source", "external_id", "url", "title", "summary", "text", "author", "published_at", "updated_at", "tags", "metrics", "meta", "crawled_at"],
        "notes": {
            "external_id": "Stable identifier within the source; (source, external_id) is unique.",
            "url": "Canonical public URL for the original item.",
            "summary": "Short plain-text summary (<= 520 characters).",
            "text": "Extracted full text, cleaned and capped at 32000 characters.",
            "tags": "Up to 12 normalized tags; indexed in the tags FTS column.",
            "metrics": "Source-specific numeric/string metrics (stars, downloads, points...).",
            "meta": "Bounded, JSON-safe source-specific metadata.",
            "published_at / updated_at / crawled_at": "UTC ISO-8601 timestamps (or empty string).",
        },
    },
    "layout": {
        "catalog": "catalog.json",
        "schema": "metadata/schema.json",
        "indexMetadata": "index/lemph-index.json",
        "sourceManifest": "sources/<source>/manifest.json",
        "sourceRecords": "sources/<source>/records.jsonl.gz",
    },
}


def write_jsonl_gz(path: Path, records: list[dict]) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw_bytes = 0
    with path.open("wb") as raw_handle:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw_handle, compresslevel=6, mtime=0) as gz:
            for record in records:
                line = (export_line(record) + "\n").encode("utf-8")
                raw_bytes += len(line)
                gz.write(line)
    return {
        "records": len(records),
        "gzBytes": path.stat().st_size,
        "rawBytes": raw_bytes,
        "sha256": util.sha256_file(path),
    }


def read_jsonl_gz_bytes(data: bytes) -> list[dict]:
    records: list[dict] = []
    raw = gzip.decompress(data)
    for line in raw.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if validate_record(record):
            records.append(record)
    return records


def _ordered_rows(index: SearchIndex) -> list[dict]:
    rows = index.source_rows()
    order = {slug: i for i, slug in enumerate(DEFAULT_SOURCE_ORDER)}
    rows.sort(key=lambda r: (order.get(r["slug"], 999), r["slug"]))
    return rows


def build_index_meta(settings: Settings, index: SearchIndex) -> dict:
    stats = index.stats()
    rows = _ordered_rows(index)
    return {
        "schema": SCHEMA_VERSION,
        "engine": "Lemph Engine",
        "engineVersion": settings.engine_version,
        "builtAt": util.iso_now(),
        "documents": stats["documents"],
        "sourceCount": stats["sources"],
        "dbBytes": stats["dbBytes"],
        "sources": [
            {
                "source": r["slug"],
                "recordCount": r["recordCount"],
                "bytes": r["archiveBytes"],
                "crawledAt": r["crawledAt"],
                "sha256": (r["manifest"] or {}).get("sha256", ""),
            }
            for r in rows
        ],
        "note": "The searchable SQLite FTS5 index lives on the Lemph host; this file records its metadata. Rebuild it from the remote manifests and records at any time.",
    }


def build_catalog(settings: Settings, index: SearchIndex) -> dict:
    rows = _ordered_rows(index)
    sources: list[dict] = []
    records_bytes = 0
    metadata_bytes = 0
    for row in rows:
        manifest = dict(row["manifest"] or {})
        slug = row["slug"]
        if slug in SOURCES:
            manifest.update(manifest_source_fields(slug))
        manifest.setdefault("source", slug)
        manifest["recordCount"] = row["recordCount"]
        manifest["bytes"] = row["archiveBytes"]
        manifest.setdefault("crawledAt", row["crawledAt"])
        manifest.setdefault("recordsFile", "records.jsonl.gz")
        metadata_bytes += len(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        records_bytes += int(row["archiveBytes"] or 0)
        sources.append(manifest)
    schema_bytes = len(json.dumps(SCHEMA_DOC, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return {
        "schema": SCHEMA_VERSION,
        "engine": "Lemph Engine",
        "engineVersion": settings.engine_version,
        "recordSchema": "lemph.record.v1",
        "generatedAt": util.iso_now(),
        "remoteRoot": f"/{settings.remote_root}",
        "totals": {
            "documents": sum(int(s.get("recordCount") or 0) for s in sources),
            "sources": len(sources),
            "recordsBytes": records_bytes,
            "metadataBytes": metadata_bytes + schema_bytes + len(README_TEXT.encode("utf-8")),
            "archiveBytes": records_bytes + metadata_bytes + schema_bytes + len(README_TEXT.encode("utf-8")),
        },
        "storage": {
            "capacityBytes": settings.capacity_bytes,
            "kind": "remote-ftps-archive",
            "root": f"/{settings.remote_root}",
        },
        "sources": sources,
    }


def _write_cache(path: Path, data: bytes | str) -> None:
    util.atomic_write(path, data)


def _publish_metadata(remote: RemoteArchive | None, settings: Settings, index: SearchIndex) -> tuple[dict, dict]:
    catalog = build_catalog(settings, index)
    index_meta = build_index_meta(settings, index)
    catalog_bytes = util.stable_json(catalog, pretty=True).encode("utf-8")
    index_bytes = util.stable_json(index_meta, pretty=True).encode("utf-8")
    schema_bytes = util.stable_json(SCHEMA_DOC, pretty=True).encode("utf-8")
    readme_bytes = README_TEXT.encode("utf-8")
    _write_cache(settings.cache_dir / "catalog.json", catalog_bytes)
    _write_cache(settings.cache_dir / "index" / "lemph-index.json", index_bytes)
    if remote is not None:
        remote.upload_bytes("README.md", readme_bytes)
        remote.upload_bytes("metadata/schema.json", schema_bytes)
        remote.upload_bytes("index/lemph-index.json", index_bytes)
        remote.upload_bytes("catalog.json", catalog_bytes)
    return catalog, index_meta


def init_remote(settings: Settings, log: Log = print) -> dict:
    settings.ensure_dirs()
    with archive_lock(settings):
        with RemoteArchive(settings) as remote:
            remote.upload_bytes("README.md", README_TEXT.encode("utf-8"))
            remote.upload_bytes("metadata/schema.json", util.stable_json(SCHEMA_DOC, pretty=True).encode("utf-8"))
            created_catalog = False
            try:
                remote.read_bytes("catalog.json")
            except RemoteNotFound:
                index = SearchIndex(settings.db_path)
                catalog = build_catalog(settings, index)
                remote.upload_bytes("catalog.json", util.stable_json(catalog, pretty=True).encode("utf-8"))
                created_catalog = True
            log(f"Archive layout ready at /{settings.remote_root}/ (catalog {'created' if created_catalog else 'kept'}).")
            return {"root": f"/{settings.remote_root}", "catalogCreated": created_catalog}


def crawl(
    settings: Settings,
    *,
    slugs: list[str] | None = None,
    quick: bool = False,
    limit: int | None = None,
    upload: bool = True,
    log: Log = print,
) -> dict:
    settings.ensure_dirs()
    chosen = list(slugs) if slugs else list(DEFAULT_SOURCE_ORDER)
    unknown = [slug for slug in chosen if slug not in SOURCES]
    if unknown:
        raise ValueError(f"Unknown source(s): {', '.join(unknown)}")
    if limit is not None and limit <= 0:
        raise ValueError("--limit must be greater than zero.")
    if upload and not settings.remote_configured:
        raise RuntimeError("The remote archive is not configured. Use --no-upload for a local-only crawl.")

    started = time.monotonic()
    run_id = new_run_id()
    report: dict[str, Any] = {
        "runId": run_id,
        "startedAt": util.iso_now(),
        "quick": quick,
        "limit": limit,
        "uploaded": bool(upload),
        "sources": [],
    }
    with archive_lock(settings):
        index = SearchIndex(settings.db_path)
        remote: RemoteArchive | None = None
        if upload:
            remote = RemoteArchive(settings)
            try:
                remote.connect()
            except Exception:
                remote.close()
                raise
        try:
            # Connectors are independent HTTP crawlers, so fetch and stage a few
            # sources in parallel. Remote uploads and SQLite commits stay on this
            # thread (one FTPS connection, one writer) as each source finishes.
            def fetch_and_stage(slug: str) -> dict:
                info = SOURCES[slug]
                source_started = time.monotonic()
                log(f"[{slug}] crawling {info.name}…")
                try:
                    result = run_connector(slug, quick=quick, limit=limit)
                except Exception as exc:
                    msg = f"{type(exc).__name__}: {str(exc)[:180]}"
                    return {"ok": False, "slug": slug, "error": msg, "durationMs": int((time.monotonic() - source_started) * 1000)}
                if not result.records:
                    msg = "; ".join(result.errors[:3]) or "connector returned no records"
                    return {"ok": False, "slug": slug, "error": msg, "durationMs": int((time.monotonic() - source_started) * 1000)}
                stage_path = settings.stage_dir / run_id / f"{slug}.jsonl.gz"
                try:
                    shard = write_jsonl_gz(stage_path, result.records)
                except Exception as exc:
                    return {"ok": False, "slug": slug, "error": f"staging failed: {str(exc)[:160]}", "durationMs": int((time.monotonic() - source_started) * 1000)}
                return {
                    "ok": True, "slug": slug, "result": result, "records": result.records,
                    "stage_path": stage_path, "shard": shard, "durationMs": int((time.monotonic() - source_started) * 1000),
                }

            try:
                requested_workers = int(os.environ.get("LEMPH_CRAWL_WORKERS", "4"))
            except ValueError:
                requested_workers = 4
            worker_count = max(1, min(6, requested_workers, len(chosen)))
            order_index = {slug: i for i, slug in enumerate(DEFAULT_SOURCE_ORDER)}
            with ThreadPoolExecutor(max_workers=worker_count, thread_name_prefix="lemph-crawl") as pool:
                future_map = {pool.submit(fetch_and_stage, slug): slug for slug in chosen}
                for future in as_completed(future_map):
                    slug = future_map[future]
                    info = SOURCES[slug]
                    try:
                        fetched = future.result()
                    except Exception as exc:
                        fetched = {"ok": False, "slug": slug, "error": f"{type(exc).__name__}: {str(exc)[:180]}", "durationMs": 0}
                    if not fetched.get("ok"):
                        msg = fetched.get("error") or "crawl failed"
                        log(f"[{slug}] FAILED: {msg}")
                        report["sources"].append({
                            "source": slug, "name": info.name, "status": "failed",
                            "records": 0, "bytes": 0, "durationMs": int(fetched.get("durationMs") or 0),
                            "errors": [msg],
                        })
                        continue
                    records = fetched["records"]
                    result = fetched["result"]
                    stage_path = fetched["stage_path"]
                    shard = fetched["shard"]
                    crawled_at = util.iso_now()
                    manifest = {
                        **manifest_source_fields(slug),
                        "schema": SCHEMA_VERSION,
                        "engineVersion": settings.engine_version,
                        "runId": run_id,
                        "crawledAt": crawled_at,
                        "durationMs": int(fetched.get("durationMs") or 0),
                        "recordCount": len(records),
                        "bytes": shard["gzBytes"],
                        "uncompressedBytes": shard["rawBytes"],
                        "sha256": shard["sha256"],
                        "recordsFile": "records.jsonl.gz",
                        "quick": bool(quick),
                        "limit": limit,
                        "endpoints": result.endpoints[:12],
                        "errors": result.errors[:12],
                        "partial": bool(result.errors),
                        "remotePath": f"/{settings.remote_root}/sources/{slug}/",
                    }
                    commit_started = time.monotonic()
                    try:
                        if remote is not None:
                            remote.upload_bytes(f"sources/{slug}/records.jsonl.gz", stage_path.read_bytes())
                            remote.upload_bytes(
                                f"sources/{slug}/manifest.json",
                                util.stable_json(manifest, pretty=True).encode("utf-8"),
                            )
                        indexed = index.update_source(manifest, records)
                        _write_cache(settings.cache_dir / "sources" / slug / "manifest.json", util.stable_json(manifest, pretty=True))
                        # Keep a local metadata copy of what was archived; data shards are staged only.
                        try:
                            stage_path.unlink()
                        except OSError:
                            pass
                    except Exception as exc:
                        msg = f"archive/index failed: {str(exc)[:180]}"
                        log(f"[{slug}] FAILED: {msg}")
                        report["sources"].append({
                            "source": slug, "name": info.name, "status": "failed",
                            "records": 0, "bytes": shard["gzBytes"],
                            "durationMs": int(fetched.get("durationMs") or 0),
                            "errors": [msg],
                        })
                        continue
                    commit_ms = int((time.monotonic() - commit_started) * 1000)
                    where = "archived" if remote is not None else "local-only"
                    log(
                        f"[{slug}] {indexed} docs · {human_bytes(shard['gzBytes'])} compressed · "
                        f"{fetched.get('durationMs', 0) / 1000:.1f}s fetch"
                        + (f" + {commit_ms / 1000:.1f}s {where}" if remote is not None else f" · {where}")
                        + (f" · {len(result.errors)} notes" if result.errors else "")
                    )
                    report["sources"].append({
                        "source": slug, "name": info.name, "status": "ok",
                        "records": indexed, "bytes": shard["gzBytes"], "uncompressedBytes": shard["rawBytes"],
                        "durationMs": int(fetched.get("durationMs") or 0), "commitMs": commit_ms,
                        "partial": bool(result.errors), "sha256": shard["sha256"], "errors": result.errors[:12],
                    })
            report["sources"].sort(key=lambda item: order_index.get(item["source"], 999))
            # Always refresh metadata when there is something in the index.
            if index.total_docs() > 0:
                try:
                    with_remote = remote if upload else None
                    catalog, index_meta = _publish_metadata(with_remote, settings, index)
                    index.set_meta_many({
                        "index_built_at": index_meta["builtAt"],
                        "last_run_id": run_id,
                        "last_crawl_at": util.iso_now(),
                    })
                    report["catalog"] = catalog["totals"]
                    if with_remote is not None:
                        log(
                            f"Published catalog: {catalog['totals']['documents']} docs across "
                            f"{catalog['totals']['sources']} sources · {human_bytes(catalog['totals']['archiveBytes'])} on /{settings.remote_root}/"
                        )
                except Exception as exc:
                    msg = f"metadata publish failed: {str(exc)[:180]}"
                    log(f"[catalog] FAILED: {msg}")
                    report["catalogError"] = msg
            try:
                index.optimize()
            except Exception:
                pass
            report["finishedAt"] = util.iso_now()
            report["durationMs"] = int((time.monotonic() - started) * 1000)
            ok_sources = [s for s in report["sources"] if s["status"] == "ok"]
            failed_sources = [s for s in report["sources"] if s["status"] != "ok"]
            report["totals"] = {
                "processed": len(report["sources"]),
                "ok": len(ok_sources),
                "failed": len(failed_sources),
                "records": sum(s["records"] for s in ok_sources),
                "bytes": sum(s["bytes"] for s in ok_sources),
            }
            try:
                index.set_meta("last_crawl_json", json.dumps({k: report[k] for k in ("runId", "startedAt", "finishedAt", "quick", "uploaded", "totals")}, separators=(",", ":")))
                index.set_meta("last_crawl_detail", json.dumps(report, ensure_ascii=False, separators=(",", ":")))
            except Exception:
                pass
            # Remove the now-empty staging run folder.
            try:
                shutil.rmtree(settings.stage_dir / run_id, ignore_errors=True)
            except Exception:
                pass
        finally:
            if remote is not None:
                remote.close()
    return report


def restore_from_remote(settings: Settings, *, log: Log = print, reset: bool = True) -> dict:
    settings.ensure_dirs()
    if not settings.remote_configured:
        raise RuntimeError("The remote archive is not configured.")
    started = time.monotonic()
    with archive_lock(settings):
        index = SearchIndex(settings.db_path)
        if reset:
            index.reset()
        remote = RemoteArchive(settings)
        remote.connect()
        try:
            catalog: dict | None = None
            try:
                raw = remote.read_bytes("catalog.json")
                catalog = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception as exc:
                log(f"catalog.json unavailable ({str(exc)[:100]}); scanning sources/ instead.")
            manifests: list[dict] = []
            if isinstance(catalog, dict) and catalog.get("sources"):
                manifests = [dict(m) for m in catalog["sources"] if isinstance(m, dict) and m.get("source")]
            else:
                try:
                    names = [n for n in remote.list_dir("sources", facts=True) if n[1] in ("dir", "file", "cdir")]
                except Exception:
                    names = []
                for item in names:
                    slug = item[0] if isinstance(item, tuple) else item
                    try:
                        m = json.loads(remote.read_text(f"sources/{slug}/manifest.json"))
                        if isinstance(m, dict) and m.get("source"):
                            manifests.append(m)
                    except Exception:
                        continue
            order = {slug: i for i, slug in enumerate(DEFAULT_SOURCE_ORDER)}
            manifests.sort(key=lambda m: (order.get(m.get("source", ""), 999), m.get("source", "")))
            restored_sources: list[dict] = []
            for manifest in manifests:
                slug = manifest.get("source")
                if not slug or slug not in SOURCES:
                    continue
                log(f"[{slug}] restoring {manifest.get('recordCount', '?')} records from archive…")
                try:
                    data = remote.read_bytes(f"sources/{slug}/records.jsonl.gz")
                    expected = manifest.get("sha256") or ""
                    actual = util.sha256_bytes(data)
                    if expected and actual != expected:
                        raise StorageError(f"checksum mismatch for {slug}: expected {expected[:12]}, got {actual[:12]}")
                    records = read_jsonl_gz_bytes(data)
                    if not records:
                        raise StorageError(f"no valid records in {slug}")
                    count = index.update_source(manifest, records)
                    _write_cache(settings.cache_dir / "sources" / slug / "manifest.json", util.stable_json(manifest, pretty=True))
                    restored_sources.append({"source": slug, "records": count, "bytes": len(data), "sha256": actual})
                    log(f"[{slug}] restored {count} records")
                except Exception as exc:
                    log(f"[{slug}] restore FAILED: {str(exc)[:150]}")
                    restored_sources.append({"source": slug, "records": 0, "error": str(exc)[:180]})
            if index.total_docs() == 0:
                raise RuntimeError("No sources could be restored from the remote archive.")
            index.optimize()
            restored_at = util.iso_now()
            index.set_meta_many({
                "restored_at": restored_at,
                "index_built_at": (catalog or {}).get("generatedAt") or restored_at,
            })
            catalog_local = build_catalog(settings, index)
            index_meta = build_index_meta(settings, index)
            _write_cache(settings.cache_dir / "catalog.json", util.stable_json(catalog_local, pretty=True))
            _write_cache(settings.cache_dir / "index" / "lemph-index.json", util.stable_json(index_meta, pretty=True))
        finally:
            remote.close()
    return {
        "restoredAt": util.iso_now(),
        "durationMs": int((time.monotonic() - started) * 1000),
        "documents": index.total_docs(),
        "sources": restored_sources,
    }


def status_report(settings: Settings, *, remote_snapshot: bool = False) -> dict:
    settings.ensure_dirs()
    index = SearchIndex(settings.db_path)
    stats = index.stats()
    rows = _ordered_rows(index)
    source_list = []
    for row in rows:
        manifest = row["manifest"] or {}
        source_list.append({
            "source": row["slug"],
            "name": row["name"],
            "category": row["category"],
            "records": row["recordCount"],
            "bytes": row["archiveBytes"],
            "crawledAt": row["crawledAt"],
            "sha256": manifest.get("sha256", ""),
            "partial": bool(manifest.get("partial")),
            "errors": manifest.get("errors") or [],
            "remotePath": manifest.get("remotePath", ""),
        })
    report: dict[str, Any] = {
        "engine": "Lemph Engine",
        "engineVersion": settings.engine_version,
        "dataDir": str(settings.data_dir),
        "dbPath": str(settings.db_path),
        "remoteConfigured": settings.remote_configured,
        "remoteRoot": f"/{settings.remote_root}",
        "stats": stats,
        "sources": source_list,
        "missingSources": [slug for slug in DEFAULT_SOURCE_ORDER if slug not in {r["slug"] for r in rows}],
        "lastCrawl": None,
    }
    try:
        last_crawl = index.get_meta("last_crawl_json")
        if last_crawl:
            report["lastCrawl"] = json.loads(last_crawl)
    except Exception:
        pass
    if remote_snapshot and settings.remote_configured:
        try:
            with RemoteArchive(settings) as remote:
                remote_catalog = json.loads(remote.read_text("catalog.json"))
                report["remote"] = {
                    "generatedAt": remote_catalog.get("generatedAt"),
                    "totals": remote_catalog.get("totals"),
                    "sources": [
                        {"source": s.get("source"), "recordCount": s.get("recordCount"), "crawledAt": s.get("crawledAt"), "sha256": s.get("sha256")}
                        for s in remote_catalog.get("sources") or []
                    ],
                }
        except Exception as exc:
            report["remoteError"] = str(exc)[:160]
    return report
