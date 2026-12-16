"""Command-line interface for Lemph Engine."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import load_settings
from .connectors import DEFAULT_SOURCE_ORDER, SOURCES
from .pipeline import (
    crawl,
    human_bytes,
    init_remote,
    restore_from_remote,
    status_report,
)


def _settings_from_args(args):
    env_file = getattr(args, "env_file", None)
    settings = load_settings(env_file) if env_file is not None else load_settings()
    data_dir = getattr(args, "data_dir", None)
    if data_dir:
        settings.data_dir = Path(data_dir)
        settings.db_path = settings.data_dir / "lemph.db"
    return settings


def cmd_sources(args) -> int:
    for slug in DEFAULT_SOURCE_ORDER:
        info = SOURCES[slug]
        print(f"{slug:<14} {info.category:<10} {info.name:<20} {info.description}")
    return 0


def cmd_init_remote(args) -> int:
    settings = _settings_from_args(args)
    result = init_remote(settings)
    if args.json:
        print(json.dumps(result, indent=2))
    return 0


def cmd_crawl(args) -> int:
    settings = _settings_from_args(args)
    names = [n for n in args.sources if n != "all"]
    slugs = names or list(DEFAULT_SOURCE_ORDER)
    try:
        report = crawl(
            settings,
            slugs=slugs,
            quick=args.quick,
            limit=args.limit,
            upload=not args.no_upload,
        )
    except Exception as exc:
        print(f"lemph crawl: {exc}", file=sys.stderr)
        return 2
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    totals = report.get("totals") or {}
    print(
        f"\nRun {report['runId']} — {totals.get('ok', 0)}/{totals.get('processed', 0)} sources ok · "
        f"{totals.get('records', 0):,} docs · {human_bytes(totals.get('bytes', 0))} compressed · "
        f"{report.get('durationMs', 0) / 1000:.1f}s"
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if totals.get("ok", 0) > 0 else 1


def cmd_restore(args) -> int:
    settings = _settings_from_args(args)
    from .index import SearchIndex

    index = SearchIndex(settings.db_path)
    if index.total_docs() > 0 and not args.force:
        print(
            f"Local index already has {index.total_docs():,} documents. Use --force to replace it from the remote archive.",
            file=sys.stderr,
        )
        return 2
    try:
        report = restore_from_remote(settings, reset=True)
    except Exception as exc:
        print(f"lemph restore: {exc}", file=sys.stderr)
        return 1
    print(
        f"Restored {report['documents']:,} documents from /{settings.remote_root}/ in "
        f"{report['durationMs'] / 1000:.1f}s."
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["documents"] > 0 else 1


def cmd_status(args) -> int:
    settings = _settings_from_args(args)
    report = status_report(settings, remote_snapshot=args.remote)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    stats = report["stats"]
    print(f"Lemph Engine {report['engineVersion']} · data {report['dataDir']} · archive /{settings.remote_root}/")
    print(
        f"Index: {stats['documents']:,} docs · {stats['sources']} sources · "
        f"{human_bytes(stats['archiveBytes'])} archived data · {human_bytes(stats['dbBytes'])} local DB"
    )
    print(f"Last index build: {stats['builtAt'] or '—'} · last restore: {stats['restoredAt'] or '—'}")
    print()
    print(f"{'SOURCE':<14} {'RECORDS':>8} {'ARCHIVE':>10} {'CRAWLED':<21} NOTES")
    for row in report["sources"]:
        note = f"{len(row['errors'])} notes" if row["partial"] else ""
        print(f"{row['source']:<14} {row['records']:>8,} {human_bytes(row['bytes']):>10} {str(row['crawledAt']):<21} {note}")
    if report["missingSources"]:
        print("\nNot yet crawled: " + ", ".join(report["missingSources"]))
    if args.remote:
        if report.get("remote"):
            remote = report["remote"]
            print(f"\nRemote catalog generated {remote.get('generatedAt')}: {remote.get('totals', {}).get('documents', 0):,} docs, {human_bytes(remote.get('totals', {}).get('archiveBytes', 0))}")
            local = {r["source"]: r["sha256"] for r in report["sources"]}
            for item in remote.get("sources", []):
                match = "match" if local.get(item.get("source")) == item.get("sha256") else "DIFFERS"
                print(f"  {item.get('source'):<14} {item.get('recordCount', 0):>7,} docs · {match}")
        elif report.get("remoteError"):
            print(f"\nRemote check failed: {report['remoteError']}")
    return 0


def cmd_search(args) -> int:
    settings = _settings_from_args(args)
    from .index import SearchIndex

    index = SearchIndex(settings.db_path)
    data = index.search(args.query, source=args.source, sort=args.sort, page=args.page, limit=args.limit)
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    if not data["results"]:
        print("No results.")
        return 0
    print(f"{data['total']:,} results · {data['tookMs']} ms")
    for item in data["results"]:
        import re

        snippet = re.sub(r"<[^>]+>", "", item["snippetHtml"]).replace("\n", " ")
        print(f"\n[{item['source']}] {item['title']}\n  {item['url']}\n  {snippet[:220]}")
    return 0


def cmd_serve(args) -> int:
    settings = _settings_from_args(args)
    from .app import run_server

    run_server(settings)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lemph", description="Lemph Engine — a small search engine over a hand-crawled index.")
    parser.add_argument("--version", action="version", version=f"Lemph Engine {__version__}")
    parser.add_argument("--env-file", default=None, help="Path to an env file (default: $LEMPH_ENV_FILE or ~/.config/lemph/lemph.env)")
    parser.add_argument("--data-dir", default=None, help="Override the local data directory")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("sources", help="List all configured sources")
    p.set_defaults(func=cmd_sources)

    p = sub.add_parser("init-remote", help="Create the remote archive layout (README, schema, catalog)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_init_remote)

    p = sub.add_parser("crawl", help="Crawl sources, archive them, and update the local index")
    p.add_argument("sources", nargs="*", help="Source slugs to crawl (default: all)")
    p.add_argument("--quick", action="store_true", help="Fetch a smaller seed set per source")
    p.add_argument("--limit", type=int, default=None, help="Keep at most N records per source")
    p.add_argument("--no-upload", action="store_true", help="Do not upload to the remote archive (local-only)")
    p.add_argument("--report", default=None, help="Write the JSON crawl report to this path")
    p.add_argument("--json", action="store_true", help="Print the full JSON report after the summary")
    p.set_defaults(func=cmd_crawl)

    p = sub.add_parser("restore", help="Rebuild the local index from the remote archive")
    p.add_argument("--force", action="store_true", help="Replace an existing local index")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_restore)

    p = sub.add_parser("status", help="Show local index and archive status")
    p.add_argument("--json", action="store_true")
    p.add_argument("--remote", action="store_true", help="Compare local metadata with the remote catalog")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("search", help="Query the local index from the terminal")
    p.add_argument("query")
    p.add_argument("--source", default=None)
    p.add_argument("--sort", default="relevance", choices=["relevance", "recent"])
    p.add_argument("--page", type=int, default=0)
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("serve", help="Run the Lemph Engine web app")
    p.set_defaults(func=cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
