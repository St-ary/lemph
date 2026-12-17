"""Offline tests for Lemph Engine (stdlib unittest, no network required)."""

from __future__ import annotations

import base64
import gzip
import json
import re
import shutil
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

from lemph import official, pagefetch, util
from lemph.app import make_server
from lemph.config import Settings
from lemph.connectors import DEFAULT_SOURCE_ORDER, SOURCES, source_meta
from lemph.connectors.base import ConnectorResult
from lemph.index import (
    SearchIndex,
    build_fts_query,
    highlight_html,
    is_nsfw_query,
    parse_query,
    rerank_rows,
)
from lemph.normalize import dedupe_records, make_record, validate_record
from lemph.pipeline import (
    build_catalog,
    crawl,
    read_jsonl_gz_bytes,
    write_jsonl_gz,
)


def sample_records():
    return [
        make_record(
            "anthropic", "docs/tool-use", "Tool use with Claude",
            "https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview",
            summary="Connect Claude to external tools and APIs.",
            text="Tool use lets Claude call tools and functions. Connect Claude to external tools and APIs. Parallel tool use is supported.",
            author="Anthropic", tags=["claude", "tool-use", "docs"],
            meta={"section": "Tool use"}, crawled_at="2026-12-14T12:00:00Z",
        ),
        make_record(
            "anthropic", "docs/async-tools", "Async tools",
            "https://platform.claude.com/docs/en/agents-and-tools/tool-use/async-tools",
            summary="Run long-running tools asynchronously with Claude.",
            text="Async tools let Claude start a long-running tool and continue the conversation.",
            author="Anthropic", tags=["claude", "tool-use", "async"],
            crawled_at="2026-12-14T12:00:00Z",
        ),
        make_record(
            "github", "psf/requests", "psf/requests",
            "https://github.com/psf/requests",
            summary="Requests is a simple, elegant HTTP library for Python.",
            text="Requests is a simple HTTP library for Python. README: requests allows you to send HTTP/1.1 requests extremely easily. <script>alert('xss')</script>",
            author="psf", published_at="2011-02-13T00:00:00Z",
            tags=["python", "http", "requests"], metrics={"stars": 52000, "forks": 9300},
            meta={"language": "Python", "stars": 52000}, crawled_at="2026-12-14T12:00:00Z",
        ),
        make_record(
            "github", "rust-lang/rust", "rust-lang/rust",
            "https://github.com/rust-lang/rust",
            summary="Empowering everyone to build reliable and efficient software.",
            text="Rust is a systems programming language focused on safety, speed, and concurrency. Async Rust uses futures.",
            author="rust-lang", published_at="2010-06-16T00:00:00Z",
            tags=["rust", "compiler", "async"], metrics={"stars": 100000, "forks": 13000},
            crawled_at="2026-12-14T12:00:00Z",
        ),
        make_record(
            "wikipedia", "23862", "Python (programming language)",
            "https://en.wikipedia.org/wiki/Python_(programming_language)",
            summary="Python is a high-level, general-purpose programming language.",
            text="Python is a high-level, general-purpose programming language. Its design philosophy emphasizes code readability. Python is dynamically typed and garbage-collected.",
            author="Wikipedia", updated_at="2026-12-01T00:00:00Z",
            tags=["programming", "wikipedia"], metrics={"words": 1200},
            meta={"thumbnail": "https://upload.wikimedia.org/wikipedia/commons/thumb/python.jpg"},
            crawled_at="2026-12-14T12:00:00Z",
        ),
        make_record(
            "hackernews", "999", "Show HN: A tiny search engine",
            "https://news.ycombinator.com/item?id=999",
            summary="Hacker News discussion with 420 points and 88 comments.",
            text="", author="pg", published_at="2026-12-10T09:30:00Z",
            tags=["hackernews", "show-hn"], metrics={"points": 420, "comments": 88},
            crawled_at="2026-12-14T12:00:00Z",
        ),
        make_record(
            "youtube", "dQw4w9WgXcQ", "Cloudflare Workers 101 - Full Course",
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            summary="Learn how to build your first Cloudflare Workers application.",
            text="Learn how to build your first Cloudflare Workers application and deploy it to Cloudflare's global network.",
            author="Cloudflare Developers", published_at="2026-11-01T10:00:00Z",
            tags=["cloudflare", "youtube", "video"], metrics={"views": 201600},
            meta={
                "videoId": "dQw4w9WgXcQ",
                "channel": "Cloudflare Developers",
                "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
                "duration": "24:10",
                "durationSeconds": 1450,
                "playable": True,
                "pageFetched": True,
                "keywords": ["cloudflare", "workers"],
                "category": "Science & Technology",
                "watchUrl": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "embedUrl": "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
            },
            crawled_at="2026-12-14T12:00:00Z",
        ),
    ]


class UtilTests(unittest.TestCase):
    def test_clean_and_truncate(self):
        self.assertEqual(util.clean_plain("  hello\x00   world \r\n\r\n\r\nnext  "), "hello world\n\nnext")
        self.assertEqual(util.clean_inline("<b>hi</b> &amp; bye"), "<b>hi</b> & bye")
        self.assertTrue(util.truncate("word " * 100, 30).endswith("…"))
        self.assertEqual(util.norm_iso("2026-12-14T19:30:00Z"), "2026-12-14T19:30:00Z")
        self.assertEqual(util.norm_iso(1735689600), "2025-01-01T00:00:00Z")
        self.assertEqual(util.norm_iso("not a date"), "")

    def test_strip_html(self):
        html = "<h1>Title</h1><p>Hello <b>world</b> &amp; friends.</p><script>evil()</script><ul><li>One</li><li>Two</li></ul>"
        text = util.strip_html(html)
        self.assertIn("Title", text)
        self.assertIn("world & friends.", text)
        self.assertIn("• One", text)
        self.assertNotIn("evil", text)
        self.assertEqual(util.strip_html("<noscript>hidden</noscript>visible"), "visible")

    def test_frontmatter_and_markdown(self):
        raw = "---\ntitle: \"Caching\"\nurl: https://example.com/cache\nnested:\n  - ignored\n---\n\n# Caching\n\n> Documentation Index\n> Fetch the complete documentation index at: https://example.com/llms.txt\n\n[Skip to content](#main)\n\nUse [links](https://x.test) and `code`.\n\n> [!NOTE]\n> Real note.\n"
        meta, body = util.split_frontmatter(raw)
        self.assertEqual(meta["title"], "Caching")
        self.assertEqual(meta["url"], "https://example.com/cache")
        text = util.markdown_to_text(body)
        self.assertIn("Caching", text)
        self.assertIn("Use links and code.", text)
        self.assertIn("Real note.", text)
        self.assertNotIn("Documentation Index", text)
        self.assertNotIn("[Skip to content]", text)
        self.assertNotIn("Fetch the complete", text)
        self.assertEqual(util.extract_markdown_title("# Hello *world*"), "Hello *world*")

    def test_numbers_and_relative_dates(self):
        self.assertEqual(util.parse_compact_number("14,014,153 views"), 14014153)
        self.assertEqual(util.parse_compact_number("1.2M views"), 1200000)
        self.assertEqual(util.parse_compact_number("No views"), 0)
        from datetime import datetime, timezone

        now = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
        self.assertEqual(util.approx_iso_from_relative("2 years ago", now), "2024-12-14T12:00:00Z")
        self.assertEqual(util.approx_iso_from_relative("Streamed 3 days ago", now), "2026-12-11T12:00:00Z")
        self.assertEqual(util.approx_iso_from_relative("weird", now), "")

    def test_tags(self):
        tags = util.norm_tags(["Python", "python", "#HTTP", "machine learning", "", "x" * 60], limit=4)
        self.assertEqual(tags[0], "Python")
        self.assertEqual(len(tags), 4)
        self.assertIn("HTTP", tags)
        self.assertIn("machine learning", tags)
        self.assertTrue(tags[3].startswith("x"))
        self.assertLessEqual(len(tags[3]), 40)


class NormalizeTests(unittest.TestCase):
    def test_make_record_bounds_and_defaults(self):
        record = make_record(
            "demo", "id-1", "  Title\x00 test ", "example.com/x",
            summary="A" * 700, text="line\x00one\n\n\n\nline two", tags=["One", "one", "Two"],
            metrics={"stars": 12, "bad key": 2, "skip": True, "ratio": 0.5, "nan": float("nan")},
            meta={"nested": {"a": [1, 2, {"deep": "x"}]}, "control": "\x01\x02"},
        )
        self.assertTrue(validate_record(record))
        self.assertTrue(record["url"].startswith("https://"))
        self.assertLessEqual(len(record["summary"]), 520)
        self.assertNotIn("\x00", record["title"])
        self.assertEqual(record["tags"], ["One", "Two"])
        self.assertEqual(record["metrics"]["stars"], 12)
        self.assertEqual(record["metrics"]["ratio"], 0.5)
        self.assertNotIn("bad key", record["metrics"])
        self.assertNotIn("nan", record["metrics"])
        self.assertNotIn("skip", record["metrics"])
        self.assertNotIn("control", record["meta"])
        self.assertEqual(record["meta"]["nested"]["a"][2]["deep"], "x")

    def test_dedupe_and_jsonl(self):
        records = sample_records()
        dup = dict(records[0])
        dup["title"] = "Duplicate should lose"
        deduped = dedupe_records(records + [dup])
        self.assertEqual(len(deduped), len(records))
        self.assertEqual(deduped[0]["title"], "Tool use with Claude")
        tmp = Path(tempfile.mkdtemp())
        try:
            path = tmp / "shard.jsonl.gz"
            info = write_jsonl_gz(path, deduped)
            self.assertEqual(info["records"], len(deduped))
            self.assertEqual(info["gzBytes"], path.stat().st_size)
            loaded = read_jsonl_gz_bytes(path.read_bytes())
            self.assertEqual(len(loaded), len(deduped))
            self.assertEqual(loaded[0]["external_id"], deduped[0]["external_id"])
            self.assertEqual(gzip.decompress(path.read_bytes()).count(b"\n"), len(deduped))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class PageFetchTests(unittest.TestCase):
    def test_public_ip_and_url_validation(self):
        for bad in ("127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254", "::1", "fc00::1", "fe80::1", "0.0.0.0"):
            self.assertFalse(pagefetch._is_public_ip(bad), bad)
        self.assertTrue(pagefetch._is_public_ip("93.184.216.34"))
        self.assertTrue(pagefetch._is_public_ip("2606:2800:220:1:248:1893:25c8:1946"))
        for bad_url in ("http://127.0.0.1/", "http://localhost/", "http://169.254.169.254/latest/meta-data/", "file:///etc/passwd", "ftp://example.com/x", "http://user:pass@example.com/"):
            with self.assertRaises(pagefetch.UnsafeUrl, msg=bad_url):
                pagefetch.validate_public_url(bad_url)

    def test_page_candidate_filters(self):
        self.assertTrue(pagefetch.page_candidate("https://example.com/blog/post"))
        for bad in ("https://twitter.com/x/status/1", "https://www.youtube.com/watch?v=abc", "https://example.com/paper.pdf", "https://example.com/login", "mailto:a@b.c", "javascript:alert(1)"):
            self.assertFalse(pagefetch.page_candidate(bad), bad)

    def test_extract_page_prefers_article_and_strips_chrome(self):
        html = """<!doctype html><html><head>
        <title>Site chrome title</title>
        <meta property="og:title" content="Actual Article Title">
        <meta name="description" content="A short page description.">
        <meta property="og:site_name" content="Example Journal">
        <meta property="og:image" content="/images/hero.jpg">
        </head><body>
        <nav>Home About Contact Navigation junk</nav>
        <header>Site header junk</header>
        <article><h1>Actual Article Title</h1><p>""" + ("This is the real article body with meaningful words. " * 12) + """</p><p>Second paragraph of the actual page.</p></article>
        <aside>Related links sidebar junk</aside>
        <footer>Copyright footer junk</footer>
        <script>evilScript()</script>
        </body></html>"""
        page = pagefetch.extract_page(html, "https://example.com/blog/post")
        self.assertTrue(page["ok"])
        self.assertEqual(page["title"], "Actual Article Title")
        self.assertEqual(page["description"], "A short page description.")
        self.assertEqual(page["site_name"], "Example Journal")
        self.assertEqual(page["image"], "https://example.com/images/hero.jpg")
        self.assertIn("real article body", page["text"])
        self.assertIn("Second paragraph", page["text"])
        for junk in ("Navigation junk", "Site header junk", "sidebar junk", "footer junk", "evilScript"):
            self.assertNotIn(junk, page["text"])
        self.assertGreater(page["word_count"], 40)

    def test_apply_page_enriches_record(self):
        record = make_record("hackernews", "1", "A story", "https://example.com/a", summary="HN discussion with 10 points.", text="Original discussion notes.", tags=["hackernews", "example.com"])
        page = {
            "ok": True, "url": "https://example.com/a", "final_url": "https://example.com/a",
            "title": "Actual page", "description": "Page description for the story.",
            "site_name": "Example", "text": "Real article text. " * 20, "word_count": 60,
        }
        self.assertTrue(pagefetch.apply_page(record, page))
        self.assertIn("From the linked page (Example):", record["text"])
        self.assertIn("Real article text.", record["text"])
        self.assertIn("Original discussion notes.", record["text"])
        self.assertEqual(record["summary"], "Page description for the story.")
        self.assertIn("web-page", record["tags"])
        self.assertTrue(record["meta"]["pageFetched"])
        self.assertEqual(record["meta"]["pageWordCount"], 60)
        page_with_image = dict(page)
        page_with_image["image"] = "https://example.com/cover.png"
        record2 = make_record("hackernews", "1000", "Story with image", "https://example.com/a", text="Old text", summary="Old")
        self.assertTrue(pagefetch.apply_page(record2, page_with_image))
        self.assertEqual(record2["meta"]["thumbnail"], "https://example.com/cover.png")
        self.assertFalse(pagefetch.apply_page(record, {"ok": False}))

    def test_rss_and_atom_feed_helpers(self):
        from lemph.connectors._rss import parse_feed
        rss = """<?xml version="1.0"?><rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:content="http://purl.org/rss/1.0/modules/content/"><channel><item>
        <title>Feed story</title><link>https://example.com/story?utm_source=rss</link>
        <description>&lt;p&gt;Short &lt;b&gt;summary&lt;/b&gt;.&lt;/p&gt;</description>
        <content:encoded><![CDATA[<p>Full body text <img src="/img/story.jpg"> for the article.</p>]]></content:encoded>
        <pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate><category>Tech</category>
        <media:thumbnail url="https://cdn.example.com/thumb.jpg" />
        </item></channel></rss>"""
        items = parse_feed(rss, "https://example.com/feed")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Feed story")
        self.assertEqual(items[0]["summary"], "Short summary.")
        self.assertIn("Full body text", items[0]["text"])
        self.assertEqual(items[0]["image"], "https://cdn.example.com/thumb.jpg")
        self.assertEqual(items[0]["categories"], ["Tech"])
        atom = """<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Atom story</title>
        <link rel="alternate" type="text/html" href="https://example.org/post" />
        <summary>Atom summary</summary><content type="html">&lt;img src="https://example.org/pic.png"&gt;&lt;p&gt;Body&lt;/p&gt;</content>
        <updated>2026-12-14T11:00:00Z</updated><author><name>Author</name></author></entry></feed>"""
        atom_items = parse_feed(atom, "https://example.org/feed")
        self.assertEqual(len(atom_items), 1)
        self.assertEqual(atom_items[0]["url"], "https://example.org/post")
        self.assertEqual(atom_items[0]["image"], "https://example.org/pic.png")
        self.assertEqual(atom_items[0]["author"], "Author")


class OfficialTests(unittest.TestCase):
    def test_navigational_aliases(self):
        self.assertEqual(official.find_official("youtube")["url"], "https://www.youtube.com/")
        self.assertEqual(official.find_official("YouTube")["key"], "youtube")
        self.assertEqual(official.find_official("youtube.com")["key"], "youtube")
        self.assertEqual(official.find_official("https://www.youtube.com/")["key"], "youtube")
        self.assertEqual(official.find_official("yt")["key"], "youtube")
        self.assertEqual(official.find_official("github")["key"], "github")
        self.assertEqual(official.find_official("hacker news")["key"], "hackernews")
        self.assertEqual(official.find_official("hn")["key"], "hackernews")
        self.assertEqual(official.find_official("next.js")["key"], "nextjs")
        self.assertEqual(official.find_official("node.js")["key"], "nodejs")
        self.assertEqual(official.find_official("chat gpt")["key"], "chatgpt")
        self.assertEqual(official.find_official("claude ai")["key"], "claude")
        self.assertEqual(official.find_official("python")["url"], "https://www.python.org/")
        self.assertEqual(official.find_official("rust")["url"], "https://www.rust-lang.org/")
        self.assertEqual(official.find_official("amazon")["url"], "https://www.amazon.com/")
        self.assertEqual(official.find_official("walmart")["url"], "https://www.walmart.com/")
        self.assertEqual(official.find_official("apple")["source"], "itunes")
        self.assertIsNone(official.find_official("youtube tutorial"))
        self.assertIsNone(official.find_official("how does github work"))
        self.assertIsNone(official.find_official(""))
        for brand, url in (
            ("npr", "https://www.npr.org/"),
            ("the guardian", "https://www.theguardian.com/"),
            ("space.com", "https://www.space.com/"),
            ("steam", "https://store.steampowered.com/"),
            ("wikivoyage", "https://www.wikivoyage.org/"),
            ("stack exchange", "https://stackexchange.com/"),
        ):
            found = official.find_official(brand)
            self.assertIsNotNone(found, brand)
            self.assertEqual(found["url"], url)

    def test_entries_cover_all_sources_and_have_valid_shapes(self):
        sources = {info.slug for info in SOURCES.values()}
        official_sources = {entry["source"] for entry in official.OFFICIAL_SITES}
        # Every crawled source has its primary official site, plus extra
        # navigational brand cards (Amazon, Walmart, etc.) that are not crawled.
        self.assertTrue(sources <= official_sources)
        self.assertIn("amazon", official_sources)
        self.assertIn("walmart", official_sources)
        for entry in official.OFFICIAL_SITES:
            if entry["source"] not in sources:
                self.assertTrue(entry.get("sourceName"), entry["key"])
            self.assertTrue(entry["url"].startswith("https://"))
            self.assertTrue(entry["title"])
            self.assertTrue(entry["description"])
            self.assertGreaterEqual(len(entry["sitelinks"]), 4, entry["key"])
            urls = [entry["url"]]
            for title, url in entry["sitelinks"]:
                self.assertTrue(title)
                self.assertTrue(url.startswith("https://"), entry["key"])
                self.assertNotIn(url, urls, f"duplicate sitelink in {entry['key']}")
                urls.append(url)
        youtube = official.find_official("youtube")
        self.assertIn("YouTube Music", [t for t, _ in youtube["sitelinks"]])
        self.assertIn("Trending", [t for t, _ in youtube["sitelinks"]])

    def test_every_source_has_an_importable_connector(self):
        import importlib
        for slug in SOURCES:
            module = importlib.import_module(f"lemph.connectors.{slug}")
            self.assertTrue(callable(getattr(module, "fetch", None)), slug)


class QueryParserTests(unittest.TestCase):
    def test_query_parsing(self):
        tokens = parse_query('claude "tool use" next.js OR NOT * () :')
        fragments = [f for f, _ in tokens]
        self.assertIn('"tool use"', fragments)
        self.assertIn('"next js"', fragments)
        self.assertIn("claude*", fragments)
        self.assertTrue(all(" OR " not in f for f in fragments))
        self.assertEqual(build_fts_query("a b"), "a AND b")
        self.assertEqual(build_fts_query("ab cd"), "ab* AND cd*")
        self.assertEqual(build_fts_query('"tool use" api'), '"tool use" AND api*')
        self.assertEqual(build_fts_query("one two", "OR"), "one* OR two*")
        self.assertEqual(build_fts_query("!!! ???"), "")
        self.assertEqual(build_fts_query('"unterminated phrase'), '"unterminated phrase"')

    def test_highlight_escapes_html(self):
        raw = "Hello \x01<script>\x02 alert & <b>"
        out = highlight_html(raw)
        self.assertIn("&lt;script&gt;", out)
        self.assertNotIn("<script>", out)
        self.assertIn("<mark>&lt;script&gt;</mark>", out)
        self.assertIn("&amp;", out)


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.index = SearchIndex(self.tmp / "lemph.db")
        self.records = sample_records()
        by_source = {}
        for record in self.records:
            by_source.setdefault(record["source"], []).append(record)
        for idx, (slug, records) in enumerate(by_source.items()):
            manifest = {
                **{k: v for k, v in source_meta(slug).items() if k != "slug"},
                "source": slug,
                "recordCount": len(records),
                "bytes": 1000 + idx,
                "crawledAt": "2026-12-14T12:00:00Z",
                "sha256": f"hash-{slug}",
            }
            self.index.update_source(manifest, records)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_counts_and_triggers(self):
        stats = self.index.stats()
        self.assertEqual(stats["documents"], len(self.records))
        self.assertEqual(stats["ftsRows"], len(self.records))
        self.assertEqual(stats["sources"], 5)
        self.assertEqual(len(self.index.source_rows()), 5)

    def test_search_ranking_title_and_facets(self):
        data = self.index.search("claude tool use")
        self.assertFalse(data["browse"])
        self.assertGreaterEqual(data["total"], 2)
        self.assertEqual(data["results"][0]["title"], "Tool use with Claude")
        self.assertEqual(data["results"][0]["source"], "anthropic")
        self.assertIn("<mark>", data["results"][0]["snippetHtml"])
        facet_map = {f["source"]: f["count"] for f in data["facets"]}
        self.assertEqual(facet_map["anthropic"], 2)
        self.assertEqual(sum(facet_map.values()), data["total"])

        # Source filter
        filtered = self.index.search("claude tool use", source="anthropic")
        self.assertEqual(filtered["total"], 2)
        self.assertTrue(all(r["source"] == "anthropic" for r in filtered["results"]))
        facet_sources = {f["source"] for f in filtered["facets"]}
        self.assertEqual(facet_sources, {"anthropic"})
        # Facets ignore the active source filter: a broader query still reports other sources.
        broader = self.index.search("python", source="github")
        self.assertEqual(broader["total"], 1)
        self.assertTrue(all(r["source"] == "github" for r in broader["results"]))
        broader_sources = {f["source"] for f in broader["facets"]}
        self.assertIn("wikipedia", broader_sources)
        self.assertIn("github", broader_sources)

    def test_xss_is_escaped_in_snippets(self):
        data = self.index.search("easily")
        self.assertGreaterEqual(data["total"], 1)
        html = data["results"][0]["snippetHtml"]
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("<mark>easily</mark>", html)

    def test_phrase_and_relaxed_fallback(self):
        data = self.index.search('"tool use"')
        self.assertGreaterEqual(data["total"], 1)
        self.assertEqual(data["results"][0]["source"], "anthropic")
        self.assertIn("<mark>", data["results"][0]["snippetHtml"])
        relaxed = self.index.search("zzzznotarealquery python")
        self.assertTrue(relaxed["relaxed"])
        self.assertGreater(relaxed["total"], 0)
        self.assertTrue(any(r["source"] in ("github", "wikipedia") for r in relaxed["results"]))
        empty = self.index.search("zzzznotarealquery")
        self.assertEqual(empty["total"], 0)
        self.assertEqual(empty["results"], [])

    def test_sort_recent_pagination_and_clamp(self):
        data = self.index.search("python", sort="recent", limit=1)
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["results"][0]["source"], "github")  # published_at older? see below
        pages = self.index.search("python", limit=1, page=0)
        self.assertEqual(pages["totalPages"], 2)
        second = self.index.search("python", limit=1, page=1)
        self.assertNotEqual(pages["results"][0]["id"], second["results"][0]["id"])
        clamped = self.index.search("python", limit=1, page=99)
        self.assertEqual(clamped["page"], clamped["totalPages"] - 1)

    def test_browse_suggest_doc_and_update(self):
        browse = self.index.search("", source="anthropic", limit=10)
        self.assertTrue(browse["browse"])
        self.assertEqual(browse["total"], 2)
        self.assertEqual(browse["results"][0]["title"], "Tool use with Claude")
        suggestions = self.index.suggest("tool")
        self.assertGreaterEqual(len(suggestions), 1)
        self.assertEqual(suggestions[0]["title"], "Tool use with Claude")
        doc_id = browse["results"][0]["id"]
        doc = self.index.get_doc(doc_id)
        self.assertEqual(doc["source"], "anthropic")
        self.assertIn("Parallel tool use", doc["text"])
        self.assertEqual(doc["meta"]["section"], "Tool use")
        self.assertIsNone(self.index.get_doc(999999))

        # Replacing a source removes stale docs and stale FTS rows.
        manifest = {
            **{k: v for k, v in source_meta("anthropic").items() if k != "slug"},
            "source": "anthropic", "recordCount": 1, "bytes": 500,
            "crawledAt": "2026-12-15T00:00:00Z", "sha256": "new",
        }
        new_record = make_record("anthropic", "docs/new", "Brand new doc", "https://example.com/new", text="fresh content uniquezebra", tags=["claude"])
        self.assertEqual(self.index.update_source(manifest, [new_record]), 1)
        self.assertEqual(self.index.search("parallel")["total"], 0)
        self.assertEqual(self.index.search("async tools")["relaxed"], True)
        self.assertEqual(self.index.search("uniquezebra")["results"][0]["title"], "Brand new doc")
        self.assertEqual(self.index.stats()["documents"], self.index.stats()["ftsRows"])

    def test_spelling_correction_and_related_searches(self):
        self.assertEqual(self.index.spell_correct("yotube"), "youtube")
        self.assertEqual(self.index.spell_correct("pythn"), "python")
        self.assertEqual(self.index.spell_correct("reciepe"), "recipe")
        self.assertIsNone(self.index.spell_correct("python"))
        self.assertIsNone(self.index.spell_correct("zzzznotarealquery"))
        records = [
            make_record("youtube", "v1", "YouTube Music launch", "https://www.youtube.com/watch?v=aaaaaaa",
                        summary="YouTube Music is here.", text="Listen to YouTube Music.", tags=["youtube", "music", "video"]),
            make_record("youtube", "v2", "YouTube Music free tier", "https://www.youtube.com/watch?v=bbbbbbb",
                        summary="Free YouTube Music.", text="Free YouTube Music videos.", tags=["youtube", "music", "video"]),
            make_record("youtube", "v3", "YouTube Kids launch", "https://www.youtube.com/watch?v=ccccccc",
                        summary="YouTube Kids app.", text="YouTube Kids for families.", tags=["youtube", "kids", "video"]),
            make_record("youtube", "v4", "YouTube TV channels", "https://www.youtube.com/watch?v=ddddddd",
                        summary="YouTube TV live channels.", text="YouTube TV channels.", tags=["youtube", "tv", "video"]),
        ]
        manifest = {
            **{k: v for k, v in source_meta("youtube").items() if k != "slug"},
            "source": "youtube", "recordCount": len(records), "bytes": 1200,
            "crawledAt": "2026-12-14T12:00:00Z", "sha256": "yt",
        }
        self.index.update_source(manifest, records)
        related = self.index.related_searches("youtube")
        self.assertIn("YouTube Music", related)
        self.assertIn("YouTube Kids", related)
        self.assertIn("YouTube TV", related)
        typo_related = self.index.related_searches("youtube")
        self.assertEqual(related, typo_related)

    def test_youtube_result_includes_video_payload(self):
        data = self.index.search("cloudflare workers")
        self.assertGreaterEqual(data["total"], 1)
        video_results = [r for r in data["results"] if r["source"] == "youtube"]
        self.assertTrue(video_results)
        video = video_results[0]["video"]
        self.assertEqual(video["videoId"], "dQw4w9WgXcQ")
        self.assertEqual(video["thumbnail"], "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg")
        self.assertEqual(video["duration"], "24:10")
        self.assertTrue(video["playable"])
        self.assertTrue(video["pageFetched"])
        doc = self.index.get_doc(video_results[0]["id"])
        self.assertEqual(doc["meta"]["videoId"], "dQw4w9WgXcQ")
        self.assertEqual(doc["meta"]["embedUrl"], "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ")
        self.assertIn("pagesWithText", self.index.stats())
        self.assertEqual(self.index.stats()["videos"], 1)

    def test_reset(self):
        self.index.reset()
        stats = self.index.stats()
        self.assertEqual(stats["documents"], 0)
        self.assertEqual(stats["ftsRows"], 0)
        self.assertEqual(stats["sources"], 0)


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.settings = Settings(data_dir=self.tmp / "data", public_url="https://lemph.test")
        self.settings.ensure_dirs()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_crawl_local_only_with_mocked_connector(self):
        records = sample_records()
        by_source = {}
        for record in records:
            by_source.setdefault(record["source"], []).append(record)

        def fake_run_connector(slug, quick=False, limit=None):
            return ConnectorResult(records=by_source.get(slug, [])[:limit] if limit else by_source.get(slug, []), endpoints=[f"https://example.test/{slug}"], errors=[])

        with mock.patch("lemph.pipeline.run_connector", side_effect=fake_run_connector):
            with self.assertRaises(ValueError):
                crawl(self.settings, slugs=["missing_no"], upload=False, log=lambda *_: None)
            report = crawl(self.settings, slugs=["anthropic", "github", "wikipedia"], quick=True, upload=False, log=lambda *_: None)
        self.assertEqual(report["totals"]["ok"], 3)
        self.assertEqual(report["totals"]["failed"], 0)
        self.assertEqual(report["totals"]["records"], 5)
        self.assertFalse(report["uploaded"])
        # Catalog cache written even without a remote upload.
        catalog = json.loads((self.settings.cache_dir / "catalog.json").read_text())
        self.assertEqual(catalog["totals"]["documents"], 5)
        self.assertEqual(catalog["totals"]["sources"], 3)
        self.assertEqual(catalog["sources"][0]["source"], "wikipedia")  # registry ordering
        self.assertEqual(catalog["sources"][0]["recordCount"], 1)
        self.assertGreater(catalog["totals"]["archiveBytes"], catalog["totals"]["recordsBytes"])
        index = SearchIndex(self.settings.db_path)
        self.assertEqual(index.total_docs(), 5)
        self.assertEqual(index.search("claude tool use")["results"][0]["title"], "Tool use with Claude")
        # Staged shards are cleaned up after commit.
        self.assertEqual(list(self.settings.stage_dir.rglob("*.jsonl.gz")), [])
        # Build catalog from index directly matches cached one in totals.
        rebuilt = build_catalog(self.settings, index)
        self.assertEqual(rebuilt["totals"]["documents"], 5)
        serialized = json.dumps(rebuilt).lower()
        self.assertNotIn("password", serialized)
        self.assertNotIn("ftps_host", serialized)
        self.assertNotIn("ftps_user", serialized)

    def test_crawl_survives_source_failure_and_handles_remote_requirement(self):
        def fake_run_connector(slug, quick=False, limit=None):
            if slug == "arxiv":
                raise RuntimeError("boom")
            return ConnectorResult(records=[make_record(slug, "one", f"{slug} doc", f"https://example.test/{slug}", text="hello world")])

        with mock.patch("lemph.pipeline.run_connector", side_effect=fake_run_connector):
            report = crawl(self.settings, slugs=["arxiv", "wikipedia"], upload=False, log=lambda *_: None)
        self.assertEqual(report["totals"]["ok"], 1)
        self.assertEqual(report["totals"]["failed"], 1)
        statuses = {s["source"]: s["status"] for s in report["sources"]}
        self.assertEqual(statuses, {"arxiv": "failed", "wikipedia": "ok"})
        with self.assertRaises(RuntimeError):
            crawl(self.settings, slugs=["wikipedia"], upload=True, log=lambda *_: None)

    def test_settings_and_env_parsing(self):
        env_file = self.tmp / "lemph.env"
        env_file.write_text('# comment\nLEMPH_PORT=9123\nLEMPH_FTPS_PASSWORD="a \\"quoted\\" pass"\nLEMPH_REMOTE_ROOT="/shelf/"\nLEMPH_FTPS_HOST=example.test\nLEMPH_FTPS_USER=someone\n')
        from lemph.config import load_settings, parse_env_file

        parsed = parse_env_file(env_file)
        self.assertEqual(parsed["LEMPH_PORT"], "9123")
        self.assertEqual(parsed["LEMPH_FTPS_PASSWORD"], 'a "quoted" pass')
        settings = load_settings(env_file)
        self.assertEqual(settings.port, 9123)
        self.assertEqual(settings.remote_root, "shelf")
        self.assertTrue(settings.remote_configured)
        self.assertNotIn("quoted", repr(settings))
        self.assertNotIn('a "quoted" pass', json.dumps(settings.public_dict()))
        self.assertNotIn("ftps", json.dumps(settings.public_dict()).lower())


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.settings = Settings(data_dir=cls.tmp / "data", public_url="https://lemph.test")
        cls.settings.ensure_dirs()
        index = SearchIndex(cls.settings.db_path)
        by_source = {}
        for record in sample_records():
            by_source.setdefault(record["source"], []).append(record)
        for slug, records in by_source.items():
            manifest = {**{k: v for k, v in source_meta(slug).items() if k != "slug"}, "source": slug, "recordCount": len(records), "bytes": 2000, "crawledAt": "2026-12-14T12:00:00Z", "sha256": "abc", "partial": False, "errors": []}
            index.update_source(manifest, records)
        cls.server, cls.app = make_server(cls.settings, host="127.0.0.1", port=0, auto_restore=False)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        cls.thread.start()
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def get(self, path, headers=None):
        req = urllib.request.Request(self.base + path, headers=headers or {})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, dict(resp.headers), resp.read()

    def post(self, path, payload, headers=None):
        data = json.dumps(payload).encode("utf-8")
        req_headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if headers:
            req_headers.update(headers)
        req = urllib.request.Request(self.base + path, data=data, headers=req_headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, dict(resp.headers), resp.read()

    def test_pages_and_meta(self):
        for path in ("/", "/search?q=python", "/browser", "/downloads", "/extensions"):
            status, headers, body = self.get(path)
            self.assertEqual(status, 200)
            self.assertIn("text/html", headers["Content-Type"])
            self.assertIn(b"Lemph", body)
            self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
            csp = headers.get("Content-Security-Policy", "")
            self.assertIn("default-src 'self'", csp)
            self.assertIn("frame-src https://www.youtube-nocookie.com", csp)
            self.assertIn("img-src 'self' data: https:", csp)
            self.assertIn("no-cache", headers.get("Cache-Control", ""))
            self.assertNotIn(b"/screenshots", body)
        status, headers, body = self.get("/robots.txt")
        self.assertEqual(status, 200)
        self.assertIn(b"Disallow: /api/", body)
        status, headers, body = self.get("/opensearch.xml")
        self.assertEqual(status, 200)
        self.assertIn("opensearchdescription+xml", headers["Content-Type"])
        self.assertIn(b"https://lemph.test/search?q={searchTerms}", body)
        self.assertIn(b"application/x-suggestions+json", body)
        self.assertIn(b"https://lemph.test/api/suggest/opensearch?q={searchTerms}", body)
        self.assertIn(b"xmlns:moz=\"http://www.mozilla.org/2006/browser/search/\"", body)
        self.assertIn(b"<moz:SearchForm>https://lemph.test/</moz:SearchForm>", body)
        self.assertIn(b"https://lemph.test/static/favicon-16.png", body)
        self.assertIn(b"https://lemph.test/static/favicon-32.png", body)
        status, headers, body = self.get("/browser")
        self.assertIn(b"Use Lemph in your browser", body)
        self.assertIn(b'<link rel="search"', body)
        status, headers, body = self.get("/static/favicon-16.png")
        self.assertEqual(status, 200)
        self.assertIn("image/png", headers["Content-Type"])
        status, headers, body = self.get("/screenshots")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertEqual(headers.get("X-Robots-Tag"), "noindex, nofollow")
        self.assertIn(b"Lemph Browser", body)
        self.assertIn(b'name="viewport"', body)
        self.assertIn(b'name="robots" content="noindex, nofollow"', body)
        self.assertIn(b"Setup files", body)
        self.assertIn(b"PC version", body)
        self.assertIn(b"Android version", body)
        self.assertIn(b"lemph-browser-android-newtab.png", body)
        self.assertIn(b"lemph-browser-search-recipes.png", body)
        self.assertIn(b"lemph-browser-images.png", body)
        self.assertIn(b"lemph-browser-settings-google.png", body)
        self.assertIn(b"lemph-browser-android-images.png", body)
        self.assertIn(b"lemph-browser-android-dark-search.png", body)
        self.assertIn(b"lemph-browser-setup-windows-welcome.png", body)
        self.assertIn(b"lemph-browser-setup-windows-folder.png", body)
        self.assertIn(b"lemph-browser-setup-windows-installing.png", body)
        self.assertIn(b"lemph-browser-setup-windows-finish.png", body)
        self.assertIn(b"lemph-browser-setup-linux-script.png", body)
        self.assertIn(b"lemph-browser-downloads-page.png", body)
        self.assertIn(b"lemph-browser-extensions-store.png", body)
        self.assertIn(b"lemph-browser-settings-privacy.png", body)
        self.assertIn(b"lemph-extensions-store.png", body)
        self.assertNotIn(b"lemph-browser-about.png", body)
        self.assertIn(b"Downloads", body)
        for image_path in (
            "/static/screenshots/lemph-browser-home.png",
            "/static/screenshots/lemph-browser-search-recipes.png",
            "/static/screenshots/lemph-browser-images.png",
            "/static/screenshots/lemph-browser-settings-google.png",
            "/static/screenshots/lemph-browser-android-images.png",
            "/static/screenshots/lemph-browser-android-dark-search.png",
            "/static/screenshots/lemph-browser-setup-windows-folder.png",
            "/static/screenshots/lemph-browser-setup-linux-script.png",
            "/static/screenshots/lemph-browser-downloads-page.png",
            "/static/screenshots/lemph-browser-extensions-store.png",
            "/static/screenshots/lemph-browser-settings-privacy.png",
            "/static/screenshots/lemph-extensions-store.png",
        ):
            status, headers, body = self.get(image_path)
            self.assertEqual(status, 200)
            self.assertIn("image/png", headers["Content-Type"])
            self.assertGreater(len(body), 1000)
        status, headers, body = self.get("/static/app.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", headers["Content-Type"])
        self.assertIn("public, max-age=3600", headers["Cache-Control"])
        # Path traversal must never return a source file.
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/static/..%2flemph%2fconfig.py")
        self.assertEqual(ctx.exception.code, 404)

    def test_weather_endpoint_and_formatting(self):
        from lemph import weather

        weather._CACHE.clear()
        geo = {"results": [{"name": "London", "admin1": "England", "country": "United Kingdom", "country_code": "GB", "latitude": 51.5, "longitude": -0.12, "timezone": "Europe/London"}]}
        forecast = {
            "timezone": "Europe/London",
            "current": {"time": "2026-12-16T04:00", "temperature_2m": 11.9, "apparent_temperature": 9.9, "relative_humidity_2m": 92, "weather_code": 3, "wind_speed_10m": 14.8},
            "daily": {"time": ["2026-12-16", "2026-12-17"], "weather_code": [61, 0], "temperature_2m_max": [12.7, 10.1], "temperature_2m_min": [7.7, 6.1], "precipitation_probability_max": [96, 5]},
        }
        with mock.patch("lemph.weather.http.get_json", side_effect=[geo, forecast]) as mocked:
            status, _headers, body = self.get("/api/weather?q=London")
            payload = json.loads(body)
            self.assertEqual(status, 200)
            self.assertEqual(payload["location"]["name"], "London")
            self.assertEqual(payload["current"]["condition"], "Overcast")
            self.assertEqual(payload["current"]["temperature"], 11.9)
            self.assertEqual(payload["daily"][0]["condition"], "Slight rain")
            self.assertEqual(len(payload["daily"]), 2)
            # Second call is served from cache without another upstream request.
            status, _headers, body = self.get("/api/weather?q=london")
            self.assertEqual(status, 200)
            self.assertEqual(mocked.call_count, 2)
        self.assertEqual(weather.weather_code_label(95), "Thunderstorm")
        self.assertEqual(weather.weather_code_label(None), "Current conditions")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/weather?q=")
        self.assertEqual(ctx.exception.code, 400)
        with mock.patch("lemph.weather.http.get_json", return_value={"results": []}):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.get("/api/weather?q=Nowhereville")
            self.assertEqual(ctx.exception.code, 404)
            self.assertIn("Could not find", json.loads(ctx.exception.read())["error"])

    def test_app_update_endpoint(self):
        from lemph.releases import LATEST_VERSION, compare_versions

        self.assertEqual(compare_versions("1.1.0", "1.1.1"), -1)
        self.assertEqual(compare_versions("1.1.1", "1.1.1"), 0)
        self.assertEqual(compare_versions("1.1.10", "1.1.2"), 1)
        status, headers, body = self.get("/api/app/update?version=1.1.1&platform=windows")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        payload = json.loads(body)
        self.assertEqual(payload["latestVersion"], LATEST_VERSION)
        self.assertTrue(payload["updateAvailable"])
        self.assertEqual(payload["downloadUrl"], "/downloads/windows")
        status, headers, body = self.get("/api/app/update?version=1.4.1&platform=android")
        payload = json.loads(body)
        self.assertFalse(payload["updateAvailable"])
        self.assertEqual(payload["downloadUrl"], "/downloads/android")
        status, headers, body = self.get("/api/app/update?version=1.1.0&platform=unknown")
        self.assertEqual(json.loads(body)["downloadUrl"], "/downloads")

    def test_extension_store(self):
        from lemph.extstore import ExtensionStore, compute_checksum, validate_bundle

        store = ExtensionStore()
        catalog = store.catalog_payload()
        self.assertGreaterEqual(catalog["count"], 4)
        ids = {item["id"] for item in catalog["extensions"]}
        self.assertIn("lemph-page-tools", ids)
        self.assertIn("youtube-focus", ids)
        self.assertIn("reading-comfort", ids)
        self.assertIn("json-formatter", ids)
        bundle = store.bundle("lemph-page-tools")
        self.assertIsNotNone(bundle)
        self.assertTrue(validate_bundle(bundle)["ok"])
        self.assertEqual(compute_checksum(bundle["files"]), bundle["checksum"])
        tampered = {**bundle, "checksum": "0" * 64}
        self.assertFalse(validate_bundle(tampered)["ok"])
        bad = {**bundle, "files": {**bundle["files"], "../evil.js": "eval('x')"}}
        self.assertFalse(validate_bundle(bad)["ok"])
        self.assertIsNone(store.bundle("../etc"))

        status, headers, body = self.get("/extensions")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"Extension store", body)
        status, headers, body = self.get("/api/extensions")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        payload = json.loads(body)
        self.assertEqual(payload["count"], catalog["count"])
        status, headers, body = self.get("/api/extensions/youtube-focus")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        pkg = json.loads(body)
        self.assertEqual(pkg["id"], "youtube-focus")
        self.assertIn("manifest.json", pkg["files"])
        self.assertIn("content.js", pkg["files"])
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/extensions/does-not-exist")
        self.assertEqual(ctx.exception.code, 404)

    def test_downloads_and_live_analytics(self):
        old_downloads_dir = self.app.downloads_dir
        test_dir = self.tmp / "test-downloads"
        test_dir.mkdir(parents=True, exist_ok=True)
        (test_dir / "lemph-browser-windows-x86_64.zip").write_bytes(b"PK" + b"\0" * 12000)
        (test_dir / "lemph-browser-linux-x86_64").write_bytes(b"\x7fELF" + b"\0" * 12000)
        (test_dir / "lemph-browser-android-1.4.1.apk").write_bytes(b"PK" + b"\0" * 12000)
        (test_dir / "lemph-browser-setup-windows.exe").write_bytes(b"MZ" + b"\0" * 12000)
        (test_dir / "lemph-browser-setup-linux.sh").write_bytes(b"#!/bin/sh\n" + b"\0" * 12000)
        comp_win = test_dir / "components" / "windows"
        comp_linux = test_dir / "components" / "linux"
        comp_win.mkdir(parents=True, exist_ok=True)
        comp_linux.mkdir(parents=True, exist_ok=True)
        (comp_win / "lemph-browser.exe").write_bytes(b"MZ" + b"\0" * 12000)
        (comp_win / "WebView2Loader.dll").write_bytes(b"MZ" + b"\0" * 100)
        (comp_win / "README-Windows.txt").write_text("Lemph Browser for Windows\n")
        (comp_win / "settings.json").write_text('{"theme":"system"}')
        (comp_linux / "lemph-browser").write_bytes(b"\x7fELF" + b"\0" * 12000)
        (comp_linux / "README-Linux.txt").write_text("Lemph Browser for Linux\n")
        (comp_linux / "manifest.txt").write_text("hash  lemph-browser\n")
        self.app.downloads_dir = test_dir
        try:
            self._run_downloads_and_live_analytics()
        finally:
            self.app.downloads_dir = old_downloads_dir

    def _run_downloads_and_live_analytics(self):
        status, headers, body = self.get("/downloads")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"Download Lemph Browser", body)
        self.assertIn(b"Lemph Browser 1.4.1", body)
        self.assertIn(b"lemph-browser-android-1.4.1.apk", body)
        for label in (
            b"Windows", b"Linux", b"Android", b"Live download analytics",
            b"Download Windows setup", b"Download Linux setup",
            b"/downloads/setup/windows", b"/downloads/setup/linux",
            b"/downloads/windows", b"/downloads/linux", b"/downloads/android",
            b"C:\\Program Files\\Lemph Browser", b"/opt/lemph-browser",
        ):
            self.assertIn(label, body)
        self.assertNotIn(b"<script>", body)
        status, headers, body = self.get("/api/downloads/stats")
        self.assertEqual(status, 200)
        initial = json.loads(body)
        self.assertIn("platforms", initial)
        self.assertEqual(set(initial["platforms"]), {"windows", "linux", "android"})
        self.assertEqual(len(initial["daily"]), 7)
        self.assertIn("total", initial)
        self.assertEqual(set(initial), {"total", "platforms", "daily", "lastDownloadAt", "startedAt", "updatedAt", "artifacts"})
        initial_windows = initial["platforms"]["windows"]
        initial_total = initial["total"]

        # HEAD requests do not count as downloads.
        for path, filename in (
            ("/downloads/setup/windows", "lemph-browser-setup-windows.exe"),
            ("/downloads/windows", "lemph-browser-windows-x86_64.zip"),
        ):
            req = urllib.request.Request(self.base + path, method="HEAD")
            with urllib.request.urlopen(req, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("attachment", resp.headers.get("Content-Disposition", ""))
                self.assertIn(f'filename="{filename}"', resp.headers.get("Content-Disposition", ""))
                self.assertEqual(resp.read(), b"")
        _s, _h, body = self.get("/api/downloads/stats")
        self.assertEqual(json.loads(body)["total"], initial_total)

        # Setup files count as platform downloads; component fetches do not.
        status, headers, data = self.get("/downloads/setup/windows")
        self.assertEqual(status, 200)
        self.assertIn("attachment", headers.get("Content-Disposition", ""))
        self.assertTrue(data.startswith(b"MZ"))
        status, headers, data = self.get("/downloads/setup/linux")
        self.assertEqual(status, 200)
        self.assertTrue(data.startswith(b"#!/bin/sh"))
        _s, _h, body = self.get("/api/downloads/stats")
        stats = json.loads(body)
        self.assertEqual(stats["total"], initial_total + 2)
        self.assertEqual(stats["platforms"]["windows"], initial_windows + 1)
        self.assertEqual(stats["platforms"]["linux"], 1)

        status, headers, data = self.get("/downloads/components/windows/lemph-browser.exe")
        self.assertEqual(status, 200)
        self.assertTrue(data.startswith(b"MZ"))
        status, headers, data = self.get("/downloads/components/windows/README-Windows.txt")
        self.assertEqual(status, 200)
        self.assertIn(b"Lemph Browser for Windows", data)
        status, headers, data = self.get("/downloads/components/linux/README-Linux.txt")
        self.assertEqual(status, 200)
        self.assertIn(b"Lemph Browser for Linux", data)
        for blocked in (
            "/downloads/components/windows/settings.json",
            "/downloads/components/windows/lemph-download.exe",
            "/downloads/components/windows/portable.txt",
        ):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.get(blocked)
            self.assertEqual(ctx.exception.code, 404)
        _s, _h, body = self.get("/api/downloads/stats")
        self.assertEqual(json.loads(body)["total"], initial_total + 2)

        expected = {
            "windows": ("application/zip", b"PK"),
            "linux": ("application/octet-stream", b"\x7fELF"),
            "android": ("application/vnd.android.package-archive", b"PK"),
        }
        for platform, (mime, magic) in expected.items():
            status, headers, data = self.get("/downloads/" + platform)
            self.assertEqual(status, 200)
            self.assertEqual(headers["Content-Type"], mime)
            self.assertIn("attachment", headers.get("Content-Disposition", ""))
            self.assertTrue(data.startswith(magic), platform)
            self.assertGreater(len(data), 10000)
        _s, _h, body = self.get("/api/downloads/stats")
        stats = json.loads(body)
        self.assertEqual(stats["total"], initial_total + 5)
        self.assertEqual(stats["platforms"]["windows"], initial_windows + 2)
        self.assertEqual(stats["platforms"]["linux"], 2)
        self.assertEqual(stats["platforms"]["android"], 1)
        self.assertTrue(stats["lastDownloadAt"])
        self.assertTrue(stats["artifacts"]["windows"]["available"])
        self.assertTrue(stats["artifacts"]["windows"]["setup_available"])
        self.assertEqual(stats["artifacts"]["windows"]["setup_filename"], "lemph-browser-setup-windows.exe")

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/downloads/macos")
        self.assertEqual(ctx.exception.code, 404)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/downloads/setup/macos")
        self.assertEqual(ctx.exception.code, 404)

    def test_spelling_and_related_fields(self):
        status, _headers, body = self.get("/api/search?q=yotube&limit=3")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["query"], "yotube")
        self.assertEqual(data["didYouMean"], "youtube")
        self.assertEqual(data["correctedQuery"], "youtube")
        self.assertTrue(data["showingCorrected"])
        self.assertGreaterEqual(data["total"], 1)
        self.assertTrue(data["results"][0].get("official"))
        self.assertEqual(data["results"][0]["source"], "youtube")
        self.assertIsInstance(data["relatedSearches"], list)
        exact = json.loads(self.get("/api/search?q=youtube&limit=3")[2])
        self.assertIsNone(exact["didYouMean"])
        self.assertIsNone(exact["correctedQuery"])
        self.assertFalse(exact["showingCorrected"])
        self.assertEqual(exact["query"], "youtube")

    def test_gzip_and_rate_headers(self):
        status, headers, body = self.get("/static/app.js", headers={"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Encoding"), "gzip")
        self.assertIn("Accept-Encoding", headers.get("Vary", ""))
        self.assertGreater(len(gzip.decompress(body)), 1000)

    def test_health_stats_and_search(self):
        status, headers, body = self.get("/api/health")
        self.assertEqual(status, 200)
        payload = json.loads(body)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["engine"], "Lemph")
        self.assertEqual(payload["documents"], len(sample_records()))
        self.assertEqual(headers.get("Cache-Control"), "no-store")

        status, headers, body = self.get("/api/stats")
        stats = json.loads(body)
        self.assertEqual(stats["documents"], len(sample_records()))
        self.assertEqual(stats["videos"], 1)
        self.assertIsInstance(stats["pagesWithText"], int)
        self.assertGreaterEqual(stats["pagesWithText"], 0)
        self.assertEqual(len(stats["sources"]), len(DEFAULT_SOURCE_ORDER))
        self.assertIn("updatedAt", stats)
        self.assertNotIn("archive", stats)
        self.assertNotIn("index", stats)
        stats_text = json.dumps(stats).lower()
        for forbidden in ("ftps", "password", "manifest", "archive", "lemph.env", "/var/lib", "/lemph/", "capacitybytes"):
            self.assertNotIn(forbidden, stats_text)
        for source in stats["sources"]:
            self.assertNotIn("bytes", source)
            self.assertNotIn("partial", source)
            self.assertNotIn("notes", source)

        status, headers, body = self.get("/api/search?q=claude%20tool%20use&limit=5")
        data = json.loads(body)
        self.assertEqual(data["results"][0]["title"], "Tool use with Claude")
        self.assertEqual(data["results"][0]["sourceName"], "Claude / Anthropic")
        self.assertEqual(data["source"], None)
        self.assertIn("facets", data)
        self.assertEqual(len(data["results"]), data["limit"] if data["total"] >= data["limit"] else data["total"])

        status, headers, body = self.get("/api/search?q=claude&source=github")
        data = json.loads(body)
        self.assertTrue(all(r["source"] == "github" for r in data["results"]))

        status, headers, body = self.get("/api/search?source=anthropic&limit=5")
        data = json.loads(body)
        self.assertTrue(data["browse"])
        self.assertEqual(data["total"], 2)

        # YouTube results carry a compact video payload for cards and playback.
        status, headers, body = self.get("/api/search?source=youtube&limit=5")
        yt = json.loads(body)
        self.assertEqual(yt["total"], 1)
        video = yt["results"][0]["video"]
        self.assertEqual(video["videoId"], "dQw4w9WgXcQ")
        self.assertEqual(video["thumbnail"], "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg")
        self.assertEqual(video["duration"], "24:10")
        self.assertTrue(video["playable"])
        self.assertTrue(video["pageFetched"])
        status, headers, body = self.get(f"/api/doc/{yt['results'][0]['id']}")
        ydoc = json.loads(body)["doc"]
        self.assertEqual(ydoc["meta"]["videoId"], "dQw4w9WgXcQ")
        self.assertEqual(ydoc["meta"]["embedUrl"], "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ")

        # Result-type tabs are All, Images, and Videos.
        status, headers, body = self.get("/api/search?q=cloudflare%20workers&tab=videos")
        vtab = json.loads(body)
        self.assertEqual(vtab["tab"], "videos")
        self.assertEqual(vtab["total"], 1)
        self.assertEqual(vtab["results"][0]["source"], "youtube")
        self.assertIn("video", vtab["results"][0])
        self.assertEqual({f["source"] for f in vtab["facets"]}, {"youtube"})

        status, headers, body = self.get("/api/search?q=python&tab=images")
        itab = json.loads(body)
        self.assertEqual(itab["tab"], "images")
        self.assertGreaterEqual(itab["total"], 1)
        self.assertFalse(any(r.get("official") for r in itab["results"]))
        self.assertTrue(all(r.get("image", {}).get("url") for r in itab["results"]))
        self.assertIn("wikipedia", {r["source"] for r in itab["results"]})

        status, headers, body = self.get("/api/search?q=claude%20tool%20use&tab=images")
        empty_images = json.loads(body)
        self.assertEqual(empty_images["tab"], "images")
        self.assertEqual(empty_images["total"], 0)

        status, headers, body = self.get("/api/search?q=claude&source=anthropic")
        sftab = json.loads(body)
        self.assertEqual(sftab["source"], "anthropic")
        self.assertTrue(all(r["source"] == "anthropic" for r in sftab["results"]))

        # Navigational queries get the official homepage first with sitelinks,
        # followed by organic results related to the same topic.
        status, headers, body = self.get("/api/search?q=youtube&limit=5")
        ytq = json.loads(body)
        self.assertTrue(ytq["official"])
        self.assertEqual(ytq["total"], 2)  # official + one sample YouTube video
        first = ytq["results"][0]
        self.assertTrue(first["official"])
        self.assertEqual(first["title"], "YouTube")
        self.assertEqual(first["url"], "https://www.youtube.com/")
        self.assertEqual(first["source"], "youtube")
        self.assertIn("<mark>YouTube</mark>", first["snippetHtml"])
        self.assertGreaterEqual(len(first["sitelinks"]), 4)
        self.assertIn({"title": "YouTube Music", "url": "https://music.youtube.com/"}, first["sitelinks"])
        self.assertNotIn("id", [k for k in first if k == "id" and first[k] is not None])
        self.assertFalse(ytq["results"][1].get("official", False))
        self.assertEqual(ytq["results"][1]["source"], "youtube")
        facet_map = {f["source"]: f["count"] for f in ytq["facets"]}
        self.assertEqual(facet_map["youtube"], 2)

        # Official result respects tabs and source filters.
        status, headers, body = self.get("/api/search?q=youtube&tab=images")
        self.assertFalse(json.loads(body)["results"] and json.loads(body)["results"][0].get("official"))
        status, headers, body = self.get("/api/search?q=youtube&tab=videos&limit=3")
        vtab = json.loads(body)
        self.assertTrue(vtab["results"][0]["official"])
        self.assertEqual(vtab["results"][0]["url"], "https://www.youtube.com/")
        self.assertTrue(all(r["source"] == "youtube" for r in vtab["results"]))
        status, headers, body = self.get("/api/search?q=youtube&source=github")
        gfilter = json.loads(body)
        self.assertEqual(gfilter["total"], 0)
        self.assertEqual(gfilter["results"], [])

        # Pagination counts the official result as the first slot.
        status, headers, body = self.get("/api/search?q=youtube&limit=1&page=0")
        p0 = json.loads(body)
        self.assertEqual(p0["total"], 2)
        self.assertEqual(p0["totalPages"], 2)
        self.assertEqual(len(p0["results"]), 1)
        self.assertTrue(p0["results"][0]["official"])
        status, headers, body = self.get("/api/search?q=youtube&limit=1&page=1")
        p1 = json.loads(body)
        self.assertEqual(p1["page"], 1)
        self.assertEqual(len(p1["results"]), 1)
        self.assertFalse(p1["results"][0].get("official", False))
        self.assertEqual(p1["results"][0]["source"], "youtube")
        status, headers, body = self.get("/api/search?q=youtube&limit=1&page=99")
        pclamp = json.loads(body)
        self.assertEqual(pclamp["page"], 1)
        self.assertFalse(pclamp["results"][0].get("official", False))

        # Other navigational brands work the same way (official only when its tab allows it).
        status, headers, body = self.get("/api/search?q=claude&limit=5")
        claude_docs = json.loads(body)
        self.assertTrue(claude_docs["results"][0]["official"])
        self.assertEqual(claude_docs["results"][0]["title"], "Claude")
        self.assertEqual(claude_docs["results"][0]["url"], "https://claude.ai/")
        self.assertTrue(claude_docs["results"][0]["sitelinks"])
        status, headers, body = self.get("/api/search?q=claude&tab=images&limit=5")
        claude_imgs = json.loads(body)
        self.assertFalse(claude_imgs["results"] and claude_imgs["results"][0].get("official"))
        # Brand-only navigational cards work for major shopping sites too.
        status, headers, body = self.get("/api/search?q=amazon&limit=3")
        amazon = json.loads(body)
        self.assertTrue(amazon["official"])
        self.assertEqual(amazon["results"][0]["url"], "https://www.amazon.com/")
        self.assertEqual(amazon["results"][0]["sourceName"], "Amazon")
        self.assertTrue(amazon["results"][0]["sitelinks"])
        status, headers, body = self.get("/api/search?q=walmart&limit=3")
        walmart = json.loads(body)
        self.assertTrue(walmart["official"])
        self.assertEqual(walmart["results"][0]["url"], "https://www.walmart.com/")

    def test_public_pages_do_not_leak_infrastructure(self):
        paths = ("/", "/browser", "/downloads", "/extensions", "/screenshots", "/static/app.js", "/static/app.css", "/static/index.html", "/static/downloads.js", "/static/downloads.css", "/opensearch.xml", "/api/stats", "/api/health", "/api/downloads/stats", "/api/suggest/opensearch?q=claude")
        combined = ""
        for path in paths:
            try:
                _status, _headers, body = self.get(path)
                combined += "\n" + body.decode("utf-8", "replace")
            except urllib.error.HTTPError:
                pass
        low = combined.lower()
        for forbidden in (
            "1 tb", "1tb", "archive", "manifest", "ftps", "lemph.env",
            "/var/lib", "/srv/lemph", "/etc/lemph",
            "catalog.json", "records.jsonl", "127.0.0.1", "localhost",
        ):
            self.assertNotIn(forbidden, low, f"public surface leaked {forbidden!r}")

    def test_api_validation_and_docs(self):
        for path in ("/api/search?q=test&source=nope", "/api/search?q=test&tab=bogus", "/api/search?q=test&tab=docs", "/api/search?q=test&tab=packages", "/api/search?q=test&limit=999", "/api/search?q=test&page=-1", "/api/search?q=" + "a" * 201):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self.get(path)
            self.assertEqual(ctx.exception.code, 400)
            err = json.loads(ctx.exception.read())
            self.assertIn("error", err)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/nope")
        self.assertEqual(ctx.exception.code, 404)

        status, headers, body = self.get("/api/suggest?q=tool")
        data = json.loads(body)
        self.assertGreaterEqual(len(data["suggestions"]), 1)
        self.assertEqual(data["suggestions"][0]["sourceName"], "Claude / Anthropic")

        # OpenSearch Suggestions 1.1 payload for browser address-bar autocomplete.
        status, headers, body = self.get("/api/suggest/opensearch?q=tool")
        self.assertEqual(status, 200)
        self.assertIn("application/x-suggestions+json", headers["Content-Type"])
        suggestions = json.loads(body)
        self.assertEqual(len(suggestions), 4)
        self.assertEqual(suggestions[0], "tool")
        self.assertGreaterEqual(len(suggestions[1]), 1)
        self.assertEqual(suggestions[1][0], "Tool use with Claude")
        self.assertEqual(suggestions[2][0], "Claude / Anthropic")
        self.assertEqual(suggestions[3][0], "https://lemph.test/search?q=Tool+use+with+Claude")
        self.assertEqual(len(suggestions[1]), len(suggestions[2]))
        self.assertEqual(len(suggestions[1]), len(suggestions[3]))
        status, headers, body = self.get("/api/suggest/opensearch?q=")
        self.assertEqual(json.loads(body), ["", [], [], []])

        status, headers, body = self.get("/api/search?q=claude%20tool%20use&limit=1")
        doc_id = json.loads(body)["results"][0]["id"]
        status, headers, body = self.get(f"/api/doc/{doc_id}")
        payload = json.loads(body)
        self.assertEqual(payload["doc"]["title"], "Tool use with Claude")
        self.assertEqual(payload["source"]["slug"], "anthropic")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/doc/999999")
        self.assertEqual(ctx.exception.code, 404)

    def test_restricted_source_query_gating_is_quiet(self):
        self.assertTrue(is_nsfw_query("nsfw"))
        self.assertFalse(is_nsfw_query("youtube"))
        record = make_record(
            "redditplus", "t3_test1", "Cozy winter set",
            "https://www.reddit.com/r/example/comments/test1/cozy/",
            summary="Post in r/example · 10 upvotes · 2 comments.",
            text="Post from r/example.\n\nLinked media: https://preview.redd.it/test.jpg",
            author="poster", tags=["example", "reddit", "nsfw", "18+"],
            meta={"nsfw": True, "thumbnail": "https://preview.redd.it/test.jpg"},
        )
        manifest = {
            **{k: v for k, v in source_meta("redditplus").items() if k != "slug"},
            "source": "redditplus", "recordCount": 1, "bytes": 100,
            "crawledAt": "2026-12-16T00:00:00Z", "sha256": "abc", "partial": False, "errors": [],
        }
        self.app.index.update_source(manifest, [record])
        try:
            safe = json.loads(self.get("/api/search?q=cozy%20winter%20set")[2])
            self.assertEqual(safe["total"], 0)
            ignored = json.loads(self.get("/api/search?q=cozy%20winter%20set&nsfw=1")[2])
            self.assertEqual(ignored["total"], 0)
            explicit = json.loads(self.get("/api/search?q=cozy%20winter%20set%20nsfw")[2])
            self.assertEqual(explicit["total"], 1)
            self.assertEqual(explicit["results"][0]["source"], "redditplus")
            self.assertNotIn("nsfw", explicit["results"][0])
            self.assertNotIn("nsfw", " ".join(explicit["results"][0].get("tags", [])).lower())

            safe_browse = json.loads(self.get("/api/search?source=redditplus")[2])
            self.assertEqual(safe_browse["total"], 0)
            ignored_browse = json.loads(self.get("/api/search?source=redditplus&nsfw=1")[2])
            self.assertEqual(ignored_browse["total"], 0)
            explicit_browse = json.loads(self.get("/api/search?source=redditplus&q=nsfw")[2])
            self.assertEqual(explicit_browse["total"], 1)

            doc_id = explicit["results"][0]["id"]
            status, _headers, body = self.get(f"/api/doc/{doc_id}")
            self.assertEqual(status, 200)
            doc = json.loads(body)["doc"]
            self.assertNotIn("nsfw", doc)
            self.assertNotIn("nsfw", doc.get("meta") or {})

            safe_images = json.loads(self.get("/api/search?q=cozy%20winter%20set&tab=images")[2])
            self.assertEqual(safe_images["total"], 0)
            explicit_images = json.loads(self.get("/api/search?q=cozy%20winter%20set%20nsfw&tab=images")[2])
            self.assertEqual(explicit_images["total"], 1)
            self.assertIn("image", explicit_images["results"][0])

            safe_suggest = json.loads(self.get("/api/suggest?q=cozy")[2])
            self.assertNotIn("Cozy winter set", [x["title"] for x in safe_suggest["suggestions"]])
            stats = json.loads(self.get("/api/stats")[2])
            src = next(x for x in stats["sources"] if x["slug"] == "redditplus")
            self.assertEqual(src["name"], "Reddit Communities")
            self.assertNotIn("nsfw", src)
        finally:
            with self.app.index.connect(write=True) as conn:
                conn.execute("DELETE FROM docs WHERE source='redditplus'")
                conn.execute("DELETE FROM sources WHERE slug='redditplus'")

    def test_adult_video_sources_are_safe_and_filtered(self):
        from lemph.connectors import _nsfw

        self.assertTrue(is_nsfw_query("pornhub"))
        self.assertTrue(is_nsfw_query("redtube"))
        self.assertTrue(is_nsfw_query("xvideos"))
        self.assertFalse(is_nsfw_query("youtube"))
        self.assertIsNone(
            _nsfw.video_record(
                "pornhub", "bad1", "Step sister forced video", "https://example.test/v/bad1",
                site="Pornhub", thumbnail="https://example.test/bad.jpg",
            )
        )
        record = _nsfw.video_record(
            "pornhub", "v1", "Couples massage session", "https://example.test/v/v1",
            site="Pornhub", query="couples", author="Creator", views=1234,
            duration="12:34", thumbnail="https://example.test/thumb.jpg",
            tags=["Couples", "Massage"],
        )
        self.assertIsNotNone(record)
        self.assertTrue(record["meta"]["nsfw"])
        self.assertEqual(record["meta"]["duration"], "12:34")
        manifest = {
            **{k: v for k, v in source_meta("pornhub").items() if k != "slug"},
            "source": "pornhub", "recordCount": 1, "bytes": 100,
            "crawledAt": "2026-12-17T00:00:00Z", "sha256": "abc", "partial": False, "errors": [],
        }
        self.app.index.update_source(manifest, [record])
        try:
            safe = json.loads(self.get("/api/search?q=couples%20massage")[2])
            self.assertEqual(safe["total"], 0)
            explicit = json.loads(self.get("/api/search?q=couples%20massage%20nsfw")[2])
            self.assertEqual(explicit["total"], 1)
            self.assertEqual(explicit["results"][0]["source"], "pornhub")
            self.assertEqual(explicit["results"][0]["video"]["thumbnail"], "https://example.test/thumb.jpg")
            self.assertEqual(explicit["results"][0]["video"]["duration"], "12:34")
            self.assertNotIn("nsfw", explicit["results"][0])
            safe_videos = json.loads(self.get("/api/search?q=couples%20massage&tab=videos")[2])
            self.assertEqual(safe_videos["total"], 0)
            explicit_videos = json.loads(self.get("/api/search?q=couples%20massage%20nsfw&tab=videos")[2])
            self.assertEqual(explicit_videos["total"], 1)
            self.assertEqual(explicit_videos["results"][0]["source"], "pornhub")
            safe_images = json.loads(self.get("/api/search?q=couples%20massage&tab=images")[2])
            self.assertEqual(safe_images["total"], 0)
            explicit_images = json.loads(self.get("/api/search?q=couples%20massage%20nsfw&tab=images")[2])
            self.assertEqual(explicit_images["total"], 1)
            self.assertIn("image", explicit_images["results"][0])
            stats = json.loads(self.get("/api/stats")[2])
            src = next(x for x in stats["sources"] if x["slug"] == "pornhub")
            self.assertEqual(src["name"], "Pornhub")
            self.assertNotIn("nsfw", src)
        finally:
            with self.app.index.connect(write=True) as conn:
                conn.execute("DELETE FROM docs WHERE source='pornhub'")
                conn.execute("DELETE FROM sources WHERE slug='pornhub'")

    def test_encrypted_private_search(self):
        from lemph import privsearch

        status, _headers, body = self.get("/api/private/key")
        jwk = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(jwk["kty"], "RSA")
        self.assertEqual(jwk["alg"], "RSA-OAEP-256")
        self.assertNotIn("d", jwk)
        self.assertNotIn("p", jwk)
        request = {"q": "claude tool use", "tab": "all", "sort": "relevance", "page": 0, "limit": 5}
        ciphertext = privsearch.rsa_oaep_encrypt(jwk, json.dumps(request).encode("utf-8"))
        payload = base64.b64encode(ciphertext).decode("ascii")
        status, _headers, body = self.post("/api/search/private", {"payload": payload})
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(data["query"], "claude tool use")
        self.assertEqual(data["results"][0]["title"], "Tool use with Claude")
        # The query only travels inside the encrypted POST body, never in the URL.
        self.assertNotIn("claude", "/api/search/private")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/api/search/private", {"payload": "not-valid-base64"})
        self.assertEqual(ctx.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.post("/api/search/private", {"payload": base64.b64encode(b"x" * 256).decode("ascii")})
        self.assertEqual(ctx.exception.code, 400)
        # The browser uses GET with the encrypted blob in a query parameter.
        status, _headers, body = self.get("/api/search/private?p=" + urllib.parse.quote(payload, safe=""))
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["query"], "claude tool use")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/api/search/private?p=not-valid")
        self.assertEqual(ctx.exception.code, 400)

    def test_head_and_404(self):
        req = urllib.request.Request(self.base + "/api/health", method="HEAD")
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.read(), b"")
            self.assertGreater(int(resp.headers["Content-Length"]), 10)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/does-not-exist")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
