"""Fetch and extract the readable content of linked public web pages.

Used by community connectors (Hacker News, Reddit link posts) so Lemph indexes
the actual article — not just the social post title. Every URL is resolved and
checked against private/loopback/link-local ranges before a connection is made,
and redirects go through the same checks.
"""

from __future__ import annotations

import gzip
import http.client
import ipaddress
import json
import re
import socket
import ssl
import zlib
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

from . import util

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 LemphEngine/1.1"
)
MAX_BYTES = 1_100_000
MAX_REDIRECTS = 3
MAX_TEXT_CHARS = 14000

_SKIP_HOSTS = {
    "twitter.com", "x.com", "facebook.com", "fb.com", "instagram.com",
    "linkedin.com", "tiktok.com", "threads.net", "bsky.app", "youtube.com",
    "youtu.be", "youtube-nocookie.com", "reddit.com", "redd.it", "imgur.com",
    "giphy.com", "pinterest.com", "telegram.org", "t.me", "discord.gg",
    "discord.com", "amazon.com", "amzn.to", "apple.com", "spotify.com",
    "open.spotify.com", "news.ycombinator.com",
}
_SKIP_EXTENSIONS = (
    ".pdf", ".zip", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".tar",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".bmp",
    ".mp4", ".webm", ".mov", ".mkv", ".avi", ".mp3", ".wav", ".ogg", ".flac",
    ".exe", ".msi", ".dmg", ".apk", ".deb", ".rpm", ".iso", ".img",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
)


class UnsafeUrl(Exception):
    pass


class PageFetchError(Exception):
    pass


def _is_public_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return _is_public_ip(str(ip.ipv4_mapped))
    return bool(ip.is_global)


def validate_public_url(url: str) -> tuple[str, str, int, str, str]:
    """Validate URL and resolve host to a public IP.

    Returns (scheme, host, port, path_with_query, pinned_ip).
    """
    if not url or len(url) > 2048:
        raise UnsafeUrl("URL is empty or too long.")
    try:
        parts = urlsplit(url.strip())
    except ValueError as exc:
        raise UnsafeUrl("Malformed URL.") from exc
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise UnsafeUrl("Only http and https pages are fetched.")
    if parts.username or parts.password:
        raise UnsafeUrl("Credentials in URLs are not fetched.")
    host = (parts.hostname or "").strip().lower().rstrip(".")
    if not host or host in ("localhost",) or host.endswith(".local") or host.endswith(".internal"):
        raise UnsafeUrl("Local hostnames are not fetched.")
    port = parts.port or (443 if scheme == "https" else 80)
    if port not in (80, 443):
        raise UnsafeUrl("Only standard web ports are fetched.")
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise UnsafeUrl("Host did not resolve.") from exc
    ips: list[str] = []
    for info in infos:
        addr = info[4][0]
        if addr not in ips:
            ips.append(addr)
    if not ips or not all(_is_public_ip(addr) for addr in ips):
        raise UnsafeUrl("Host resolves to a non-public address.")
    path = urlunsplit(("", "", parts.path or "/", parts.query, ""))
    return scheme, host, port, path, ips[0]


class _MetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.title_parts: list[str] = []
        self.in_title = False

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag == "title":
            self.in_title = True
        elif tag == "meta":
            data = {str(k).lower(): (v or "") for k, v in attrs}
            key = (data.get("property") or data.get("name") or data.get("itemprop") or "").strip().lower()
            content = util.clean_inline(data.get("content") or "", 500)
            if key and content and key not in self.meta:
                self.meta[key] = content

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)


def _strip_chrome(html: str) -> str:
    """Drop obvious non-content blocks before extraction."""
    text = re.sub(
        r"<(script|style|noscript|svg|template|iframe|canvas|form|select|button)\b[^>]*>.*?</\1\s*>",
        " ",
        html,
        flags=re.I | re.S,
    )
    return text


def extract_page(raw: str, base_url: str = "") -> dict:
    """Extract title, description, site name, and readable text from HTML."""
    if not raw:
        return {"ok": False, "url": base_url, "error": "empty page"}
    parser = _MetaParser()
    try:
        parser.feed(raw[:600000])
        parser.close()
    except Exception:
        pass
    meta = parser.meta
    title = util.clean_inline(meta.get("og:title") or meta.get("twitter:title") or "".join(parser.title_parts), 300)
    if not title:
        title = util.extract_html_title(raw)
    description = util.clean_inline(meta.get("og:description") or meta.get("description") or meta.get("twitter:description") or "", 480)
    site_name = util.clean_inline(meta.get("og:site_name") or meta.get("application-name") or "", 120)
    if not site_name:
        try:
            site_name = urlsplit(base_url).netloc.lower().removeprefix("www.")
        except Exception:
            site_name = ""

    cleaned = _strip_chrome(raw)
    # Prefer the largest <article> or <main> block when it has real content.
    candidates = re.findall(r"<(article|main)\b[^>]*>(.*?)</\1\s*>", cleaned, flags=re.I | re.S)
    body_html = ""
    if candidates:
        best = max(candidates, key=lambda item: len(item[1]))
        candidate_text = util.strip_html(best[1], max_chars=MAX_TEXT_CHARS)
        if len(candidate_text) >= 320:
            body_html = best[1]
            text = candidate_text
        else:
            body_html = ""
    if not body_html:
        body_match = re.search(r"<body\b[^>]*>(.*?)</body\s*>", cleaned, flags=re.I | re.S)
        body_html = body_match.group(1) if body_match else cleaned
        body_html = re.sub(
            r"<(nav|header|footer|aside)\b[^>]*>.*?</\1\s*>",
            " ",
            body_html,
            flags=re.I | re.S,
        )
        text = util.strip_html(body_html, max_chars=MAX_TEXT_CHARS)
    # Some sites serve plain text or put text directly in body with little markup.
    if len(text) < 180 and "<" not in raw[:200]:
        text = util.clean_plain(raw, max_chars=MAX_TEXT_CHARS)
    if len(text) < 160:
        return {"ok": False, "url": base_url, "error": "not enough readable content", "title": title, "description": description}
    if not description:
        description = util.first_meaningful_paragraph(text, 360)
    image_raw = (
        meta.get("og:image") or meta.get("og:image:secure_url") or meta.get("og:image:url")
        or meta.get("twitter:image") or meta.get("twitter:image:src") or meta.get("image") or ""
    ).strip()
    image = ""
    if image_raw:
        try:
            candidate = urljoin(base_url, image_raw)
            if candidate.startswith(("http://", "https://")):
                image = candidate[:900]
        except Exception:
            image = ""
    return {
        "ok": True,
        "url": base_url,
        "final_url": base_url,
        "title": title,
        "description": description,
        "site_name": site_name,
        "image": image,
        "text": text,
        "word_count": len(text.split()),
    }


def _decode_body(data: bytes, encoding: str) -> bytes:
    encoding = (encoding or "").lower()
    try:
        if "gzip" in encoding:
            return gzip.decompress(data)
        if "deflate" in encoding:
            try:
                return zlib.decompress(data)
            except zlib.error:
                return zlib.decompress(data, -zlib.MAX_WBITS)
    except Exception:
        return b""
    return data


def _request_once(url: str, timeout: float) -> tuple[int, dict[str, str], bytes]:
    scheme, host, port, path, pinned_ip = validate_public_url(url)
    context = ssl.create_default_context() if scheme == "https" else None
    sock: socket.socket | None = None
    response: http.client.HTTPResponse | None = None
    try:
        sock = socket.create_connection((pinned_ip, port), timeout=timeout)
        sock.settimeout(timeout)
        if scheme == "https":
            assert context is not None
            sock = context.wrap_socket(sock, server_hostname=host)
        host_header = host if port in (80, 443) else f"{host}:{port}"
        request = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host_header}\r\n"
            f"User-Agent: {USER_AGENT}\r\n"
            "Accept: text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.2\r\n"
            "Accept-Language: en-US,en;q=0.9\r\n"
            "Accept-Encoding: gzip, deflate\r\n"
            "Connection: close\r\n\r\n"
        )
        sock.sendall(request.encode("ascii", "ignore"))
        response = http.client.HTTPResponse(sock, method="GET")
        response.begin()
        status = response.status
        headers = {k.lower(): v for k, v in response.getheaders()}
        try:
            raw = response.read(MAX_BYTES + 1)
        except http.client.IncompleteRead as exc:
            raw = exc.partial
        return status, headers, raw[:MAX_BYTES]
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                pass
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def fetch_page(url: str, *, timeout: float = 9.0) -> dict:
    """Fetch a public page and return extracted readable content."""
    original = (url or "").strip()
    current = original
    try:
        for _hop in range(MAX_REDIRECTS + 1):
            status, headers, raw = _request_once(current, timeout)
            location = headers.get("location")
            if status in (301, 302, 303, 307, 308) and location:
                current = urljoin(current, location)
                continue
            if status not in (200, 203):
                return {"ok": False, "url": original, "error": f"HTTP {status}"}
            ctype = headers.get("content-type", "").lower()
            if ctype and not any(t in ctype for t in ("text/html", "application/xhtml", "text/plain")):
                return {"ok": False, "url": original, "error": f"unsupported content type {ctype[:40]}"}
            raw = _decode_body(raw, headers.get("content-encoding", ""))
            if not raw:
                return {"ok": False, "url": original, "error": "empty or undecodable response"}
            charset = "utf-8"
            if "charset=" in ctype:
                charset = ctype.split("charset=", 1)[1].split(";", 1)[0].strip().strip("\"'") or "utf-8"
            try:
                text_raw = raw.decode(charset, errors="replace")
            except LookupError:
                text_raw = raw.decode("utf-8", errors="replace")
            if "text/plain" in ctype:
                text = util.clean_plain(text_raw, max_chars=MAX_TEXT_CHARS)
                if len(text) < 160:
                    return {"ok": False, "url": original, "error": "not enough readable content"}
                return {
                    "ok": True, "url": original, "final_url": current, "title": urlsplit(current).netloc,
                    "description": util.first_meaningful_paragraph(text, 360),
                    "site_name": urlsplit(current).netloc.lower().removeprefix("www."),
                    "text": text, "word_count": len(text.split()),
                }
            extracted = extract_page(text_raw, current)
            extracted["url"] = original
            extracted["final_url"] = current
            return extracted
        return {"ok": False, "url": original, "error": "too many redirects"}
    except UnsafeUrl as exc:
        return {"ok": False, "url": original, "error": str(exc)[:160]}
    except Exception as exc:
        return {"ok": False, "url": original, "error": f"{type(exc).__name__}: {str(exc)[:120]}"}


def page_candidate(url: str) -> bool:
    """Cheap pre-filter before calling fetch_page on linked URLs."""
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return False
    if parts.scheme.lower() not in ("http", "https"):
        return False
    host = (parts.hostname or "").lower().removeprefix("www.")
    if not host or host in _SKIP_HOSTS:
        return False
    if any(host.endswith("." + skip) for skip in _SKIP_HOSTS if "." in skip):
        return False
    for skip in _SKIP_HOSTS:
        if "." not in skip and host == skip:
            return False
    path = (parts.path or "").lower()
    if any(path.endswith(ext) for ext in _SKIP_EXTENSIONS):
        return False
    if "login" in path or "signin" in path or "signup" in path:
        return False
    return True


def apply_page(record: dict, page: dict) -> bool:
    """Attach a fetched linked page's readable content to a record."""
    if not page or not page.get("ok"):
        return False
    page_text = util.clean_plain(page.get("text") or "", max_chars=15000, unescape=False)
    if len(page_text) < 160:
        return False
    site = util.clean_inline(page.get("site_name") or "", 80)
    base_text = record.get("text") or ""
    # Keep the page content first so snippets and reader previews show the page.
    prefix = f"From the linked page ({site}):" if site else "From the linked page:"
    combined = prefix + "\n\n" + page_text
    if base_text and base_text not in page_text:
        combined += "\n\nDiscussion notes:\n" + base_text
    record["text"] = util.clean_plain(combined, max_chars=32000, unescape=False)
    page_summary = util.clean_inline(page.get("description") or "", 460) or util.first_meaningful_paragraph(page_text, 340)
    if page_summary:
        record["summary"] = page_summary
    tags = list(record.get("tags") or [])
    tags.append("web-page")
    record["tags"] = util.norm_tags(tags, limit=12)
    meta = dict(record.get("meta") or {})
    meta.update({
        "pageFetched": True,
        "pageTitle": util.clean_inline(page.get("title") or "", 240),
        "pageSite": site,
        "pageWordCount": int(page.get("word_count") or len(page_text.split())),
        "pageUrl": page.get("final_url") or page.get("url") or "",
        "pageDescription": util.clean_inline(page.get("description") or "", 300),
    })
    image = str(page.get("image") or "").strip()
    if image.startswith(("http://", "https://")) and not meta.get("thumbnail"):
        meta["thumbnail"] = image[:900]
    record["meta"] = meta
    return True
