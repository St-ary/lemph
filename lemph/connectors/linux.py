"""Linux docs connector — Arch Wiki, kernel.org docs, and man7 pages."""

from __future__ import annotations

import re
import time
from urllib.parse import urljoin, urlsplit

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

ARCH_API = "https://wiki.archlinux.org/api.php"
KERNEL_HOME = "https://docs.kernel.org/"
MAN_BASE = "https://man7.org/linux/man-pages/"

ARCH_SEEDS: list[tuple[str, str]] = [
    ("Installation guide", "install"),
    ("Arch Linux", "arch"),
    ("pacman", "packages"),
    ("systemd", "systemd"),
    ("Network configuration", "networking"),
    ("Wireless network configuration", "networking"),
    ("GRUB", "boot"),
    ("Partitioning", "storage"),
    ("Btrfs", "storage"),
    ("ext4", "storage"),
    ("LVM", "storage"),
    ("OpenSSH", "security"),
    ("iptables", "security"),
    ("nftables", "security"),
    ("Docker", "containers"),
    ("Podman", "containers"),
    ("Kernel", "kernel"),
    ("NVIDIA", "hardware"),
    ("Wayland", "desktop"),
    ("Xorg", "desktop"),
    ("PipeWire", "desktop"),
    ("fstab", "storage"),
    ("Users and groups", "security"),
    ("sudo", "security"),
    ("Snapper", "storage"),
    ("zram", "performance"),
    ("Swap", "storage"),
    ("Improving performance", "performance"),
    ("Security", "security"),
    ("Power management", "hardware"),
    ("Bluetooth", "hardware"),
    ("Unified kernel image", "boot"),
    ("Secure Boot", "security"),
    ("Firewall", "security"),
    ("SSH", "security"),
    ("Git", "development"),
]

KERNEL_SECTIONS = ["admin-guide", "core-api", "locking", "kbuild", "dev-tools", "process", "filesystems", "networking", "security"]
QUICK_KERNEL_SECTIONS = ["admin-guide", "core-api", "process"]

MAN_PAGES = [
    ("man1/ls.1.html", "ls(1)"), ("man1/cat.1.html", "cat(1)"), ("man1/grep.1.html", "grep(1)"),
    ("man1/sed.1.html", "sed(1)"), ("man1/awk.1.html", "awk(1)"), ("man1/find.1.html", "find(1)"),
    ("man1/curl.1.html", "curl(1)"), ("man1/git.1.html", "git(1)"), ("man1/ssh.1.html", "ssh(1)"),
    ("man1/tar.1.html", "tar(1)"), ("man1/chmod.1.html", "chmod(1)"), ("man1/chown.1.html", "chown(1)"),
    ("man1/ps.1.html", "ps(1)"), ("man1/kill.1.html", "kill(1)"), ("man1/systemctl.1.html", "systemctl(1)"),
    ("man1/journalctl.1.html", "journalctl(1)"), ("man8/ip.8.html", "ip(8)"),
    ("man2/open.2.html", "open(2)"), ("man2/read.2.html", "read(2)"), ("man2/write.2.html", "write(2)"),
    ("man2/fork.2.html", "fork(2)"), ("man2/execve.2.html", "execve(2)"), ("man2/mmap.2.html", "mmap(2)"),
    ("man2/socket.2.html", "socket(2)"), ("man2/pipe.2.html", "pipe(2)"), ("man2/epoll_wait.2.html", "epoll_wait(2)"),
    ("man5/passwd.5.html", "passwd(5)"), ("man5/fstab.5.html", "fstab(5)"), ("man5/crontab.5.html", "crontab(5)"),
    ("man5/systemd.service.5.html", "systemd.service(5)"), ("man5/systemd.exec.5.html", "systemd.exec(5)"),
    ("man5/proc.5.html", "proc(5)"), ("man5/environ.5.html", "environ(5)"),
    ("man7/signal.7.html", "signal(7)"), ("man7/socket.7.html", "socket(7)"), ("man7/tcp.7.html", "tcp(7)"),
    ("man7/ip.7.html", "ip(7)"), ("man7/epoll.7.html", "epoll(7)"), ("man7/capabilities.7.html", "capabilities(7)"),
    ("man7/namespaces.7.html", "namespaces(7)"), ("man7/cgroups.7.html", "cgroups(7)"),
    ("man7/credentials.7.html", "credentials(7)"),
]

_LANG_SUFFIX = re.compile(
    r"\((?:Italiano|Español|Français|Deutsch|Português|Русский|日本語|中文|한국어|Polski|Nederlands|Česky|Türkçe|Magyar|Українська|فارسی|العربية|ไทย|Indonesia|Svenska|Dansk|Suomi|Norsk|Ελληνικά|Română|Български|Српски|Hrvatski|Slovenčina|עברית|हिन्दी|Tiếng Việt|Lietuvių|Latviešu|Eesti|Galego|Català|Occitan|Bosanski|Shqip|Македонски|ქართული|Հայերեն|Azərbaycanca|Қазақша|Oʻzbekcha|Simple English)\)\s*$"
)


def _arch_candidates(seed: str, count: int) -> list[str]:
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "list": "search", "srsearch": seed, "srlimit": str(count + 4), "srnamespace": "0",
    }
    data = http.get_json(http.with_query(ARCH_API, params), timeout=30, retries=2)
    titles = []
    for item in (data.get("query") or {}).get("search") or []:
        title = item.get("title") or ""
        if not title or any(ord(ch) > 127 for ch in title) or _LANG_SUFFIX.search(title):
            continue
        titles.append(title)
        if len(titles) >= count:
            break
    return titles


def _arch_parse(title: str, tag: str) -> dict | None:
    time.sleep(0.12)
    params = {
        "action": "parse", "format": "json", "formatversion": "2",
        "page": title, "prop": "text", "redirects": "1",
        "disableeditsection": "1", "disabletoc": "1",
    }
    data = http.get_json(http.with_query(ARCH_API, params), timeout=35, retries=1, max_bytes=1_200_000)
    parsed = data.get("parse") or {}
    if parsed.get("error"):
        return None
    actual_title = util.clean_inline(parsed.get("title") or title, 240)
    html = parsed.get("text") or ""
    if isinstance(html, dict):
        html = html.get("*") or ""
    text = util.strip_html(html, max_chars=24000)
    if len(text) < 150:
        return None
    pageid = parsed.get("pageid") or actual_title
    display = actual_title.replace("_", " ")
    summary = util.first_meaningful_paragraph(text, 340) or util.truncate(text, 340)
    meta = {
        "collection": "archwiki",
        "pageId": pageid,
        "wordCount": len(text.split()),
        "url": f"https://wiki.archlinux.org/title/{http.quote(actual_title.replace(' ', '_'))}",
    }
    return make_record(
        "linux",
        f"arch:{pageid}",
        display,
        meta["url"],
        summary=summary,
        text=text,
        author="Arch Wiki",
        tags=["arch-linux", "linux", "wiki", tag],
        meta=meta,
    )


def _arch_collect(quick: bool, result: ConnectorResult) -> list[dict]:
    seeds = ARCH_SEEDS[:9] if quick else ARCH_SEEDS
    per_seed = 2 if quick else 3
    titles: dict[str, str] = {}
    for seed, tag in seeds:
        try:
            for title in _arch_candidates(seed, per_seed):
                titles.setdefault(title, tag)
        except Exception as exc:
            result.errors.append(f"arch search {seed}: {str(exc)[:100]}")
    items = list(titles.items())
    records, errors = safe_parallel(lambda pair: _arch_parse(pair[0], pair[1]), items, workers=4)
    for err in errors[:6]:
        result.errors.append(f"arch page: {err[:110]}")
    return [r for r in records if r]


def _kernel_collect(quick: bool, result: ConnectorResult) -> list[dict]:
    sections = QUICK_KERNEL_SECTIONS if quick else KERNEL_SECTIONS
    per_section = 3 if quick else 4
    article_urls: list[tuple[str, str, str]] = []
    seen: set[str] = set()
    for section in sections:
        index_url = f"https://docs.kernel.org/{section}/index.html"
        try:
            html = http.get_text(index_url, timeout=30, retries=1, max_bytes=300000, accept="text/html, */*")
        except Exception as exc:
            result.errors.append(f"kernel index {section}: {str(exc)[:100]}")
            continue
        links = re.findall(r'<a[^>]+href="([^"]+\.html)"[^>]*>(.*?)</a>', html, flags=re.S)
        picked = 0
        for href, label_html in links:
            if href.startswith(("http", "#", "../", "_sources")) or "index.html" in href or "genindex" in href or "search" in href:
                continue
            url = urljoin(index_url, href)
            if url in seen:
                continue
            label = util.clean_inline(re.sub(r"<[^>]+>", "", label_html), 160)
            if not label:
                continue
            seen.add(url)
            article_urls.append((section, label, url))
            picked += 1
            if picked >= per_section:
                break
    if quick:
        article_urls = article_urls[:9]

    def fetch_article(item):
        section, label, url = item
        raw = http.get_text(url, timeout=30, retries=1, max_bytes=600000, accept="text/html, */*")
        title = util.extract_html_title(raw) or label
        title = re.sub(r"\s+[—|-]\s+The Linux Kernel documentation.*$", "", title).strip()
        text = util.strip_html(raw, max_chars=26000)
        if len(text) < 150:
            return None
        summary = util.first_meaningful_paragraph(text, 340)
        rel = urlsplit(url).path.strip("/")
        return make_record(
            "linux",
            f"kernel:{rel}",
            title,
            url,
            summary=summary,
            text=text,
            author="The Linux Kernel documentation",
            tags=["kernel", "linux", "docs", section],
            meta={"collection": "kernel-docs", "section": section, "path": rel, "wordCount": len(text.split())},
        )

    records, errors = safe_parallel(fetch_article, article_urls, workers=5)
    for err in errors[:5]:
        result.errors.append(f"kernel page: {err[:110]}")
    return [r for r in records if r]


def _man_collect(quick: bool, result: ConnectorResult) -> list[dict]:
    pages = MAN_PAGES[:8] if quick else MAN_PAGES

    def fetch_man(item):
        path, label = item
        url = MAN_BASE + path
        try:
            raw = http.get_text(url, timeout=25, retries=1, max_bytes=400000, accept="text/html, */*")
        except Exception as exc:
            return None
        text = util.strip_html(raw, max_chars=22000)
        if len(text) < 100:
            return None
        title = util.extract_html_title(raw) or label
        title = re.sub(r"\s*-\s*Linux manual page\s*$", "", title, flags=re.I).strip() or label
        section = path.split("/", 1)[0]
        summary = util.first_meaningful_paragraph(text, 340)
        meta = {"collection": "man7", "manualSection": section, "path": path, "wordCount": len(text.split())}
        return make_record(
            "linux",
            f"man:{path.removesuffix('.html')}",
            label if label and len(label) < len(title) else title,
            url,
            summary=summary,
            text=text,
            author="man7.org",
            tags=["man-page", "linux", "man7", label.split("(")[0]],
            meta=meta,
        )

    records, errors = safe_parallel(fetch_man, pages, workers=5)
    for err in errors[:5]:
        result.errors.append(f"man page: {err[:110]}")
    return [r for r in records if r]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[ARCH_API, KERNEL_HOME, MAN_BASE])
    result.records.extend(_arch_collect(quick, result))
    result.records.extend(_kernel_collect(quick, result))
    result.records.extend(_man_collect(quick, result))
    return result
