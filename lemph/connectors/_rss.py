"""Small RSS/Atom parsing helpers shared by lightweight feed connectors."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlsplit

from .. import util

_IMG_RE = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*[\"']([^\"']+)[\"']", re.I)


def _local(tag: str) -> str:
    return (tag or "").rsplit("}", 1)[-1].lower()


def _child_text(node: ET.Element, names: tuple[str, ...]) -> str:
    for child in list(node):
        if _local(child.tag) in names:
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return ""


def _all_children(node: ET.Element, names: tuple[str, ...]) -> list[ET.Element]:
    return [child for child in list(node) if _local(child.tag) in names]


def _safe_image(value: str, base_url: str) -> str:
    raw = util.clean_inline(value or "", 1000).strip()
    if not raw:
        return ""
    try:
        absolute = urljoin(base_url, raw)
        parts = urlsplit(absolute)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return ""
        if parts.hostname in ("localhost",) or not re.search(r"\.[a-z]{2,}$", parts.hostname, re.I):
            return ""
        return absolute[:900]
    except Exception:
        return ""


def _extract_image(node: ET.Element, html_bits: list[str], base_url: str) -> str:
    names = ("thumbnail", "content", "enclosure", "image", "icon")
    for child in list(node):
        lname = _local(child.tag)
        if lname not in names:
            continue
        attrs = {str(k).rsplit("}", 1)[-1].lower(): (v or "") for k, v in child.attrib.items()}
        url = attrs.get("url") or attrs.get("href") or attrs.get("src") or ""
        medium = attrs.get("medium", "").lower()
        ctype = attrs.get("type", "").lower()
        if lname == "image":
            url = url or _child_text(child, ("url", "href"))
        if lname == "enclosure" and ctype and not ctype.startswith("image/"):
            continue
        if lname == "content" and medium and medium != "image":
            continue
        if url:
            safe = _safe_image(url, base_url)
            if safe:
                return safe
    for text in html_bits:
        match = _IMG_RE.search(text or "")
        if match:
            safe = _safe_image(match.group(1), base_url)
            if safe:
                return safe
    return ""


def _rss_item(item: ET.Element, base_url: str) -> dict | None:
    title = util.clean_inline(_child_text(item, ("title",)), 300)
    link = _child_text(item, ("link", "origlink"))
    if not link:
        guid = _child_text(item, ("guid", "id"))
        if guid.startswith("http"):
            link = guid
    if not title or not link:
        return None
    raw_desc = _child_text(item, ("description", "summary"))
    raw_content = _child_text(item, ("encoded", "content"))
    summary = util.strip_html(raw_desc, max_chars=460) if raw_desc else ""
    content_text = util.strip_html(raw_content, max_chars=16000) if raw_content else ""
    if not content_text:
        content_text = util.strip_html(raw_desc, max_chars=16000) if raw_desc else ""
    if not summary:
        summary = util.first_meaningful_paragraph(content_text, 340) if content_text else util.clean_inline(title, 300)
    author = util.clean_inline(_child_text(item, ("creator", "author")), 160)
    published = util.norm_iso(_child_text(item, ("pubdate", "published", "date")))
    updated = util.norm_iso(_child_text(item, ("updated", "modified")))
    categories = []
    for child in _all_children(item, ("category", "subject")):
        value = util.clean_inline("".join(child.itertext()), 48)
        if value and value not in categories:
            categories.append(value)
    image = _extract_image(item, [raw_content, raw_desc], base_url)
    return {
        "title": title,
        "url": util.clean_inline(link, 900).strip(),
        "summary": util.clean_inline(summary, 460),
        "text": util.clean_plain(content_text, max_chars=16000, unescape=False),
        "author": author,
        "published_at": published,
        "updated_at": updated,
        "categories": categories,
        "image": image,
    }


def _atom_entry(entry: ET.Element, base_url: str) -> dict | None:
    title = util.clean_inline(_child_text(entry, ("title",)), 300)
    link = ""
    for child in list(entry):
        if _local(child.tag) != "link":
            continue
        attrs = {str(k).rsplit("}", 1)[-1].lower(): (v or "") for k, v in child.attrib.items()}
        rel = attrs.get("rel", "alternate").lower()
        href = attrs.get("href") or ""
        if href and rel in ("alternate", ""):
            if attrs.get("type", "text/html").lower().startswith("text/html"):
                link = href
                break
            link = link or href
    if not title or not link:
        return None
    raw_summary = _child_text(entry, ("summary",))
    raw_content = _child_text(entry, ("content",))
    summary = util.strip_html(raw_summary, max_chars=460) if raw_summary else ""
    content_text = util.strip_html(raw_content, max_chars=16000) if raw_content else ""
    if not content_text:
        content_text = util.strip_html(raw_summary, max_chars=16000) if raw_summary else ""
    if not summary:
        summary = util.first_meaningful_paragraph(content_text, 340) if content_text else util.clean_inline(title, 300)
    author = util.clean_inline(_child_text(entry, ("name", "author")), 160)
    published = util.norm_iso(_child_text(entry, ("published", "issued", "created")))
    updated = util.norm_iso(_child_text(entry, ("updated", "modified")))
    categories = []
    for child in _all_children(entry, ("category", "subject")):
        attrs = {str(k).rsplit("}", 1)[-1].lower(): (v or "") for k, v in child.attrib.items()}
        value = util.clean_inline(attrs.get("term") or attrs.get("label") or "".join(child.itertext()), 48)
        if value and value not in categories:
            categories.append(value)
    image = _extract_image(entry, [raw_content, raw_summary], base_url)
    return {
        "title": title,
        "url": util.clean_inline(link, 900).strip(),
        "summary": util.clean_inline(summary, 460),
        "text": util.clean_plain(content_text, max_chars=16000, unescape=False),
        "author": author,
        "published_at": published,
        "updated_at": updated,
        "categories": categories,
        "image": image,
    }


def parse_feed(raw: str, base_url: str = "") -> list[dict]:
    """Parse an RSS 2.0 or Atom document into normalized item dicts."""
    if not raw or not raw.strip():
        return []
    try:
        root = ET.fromstring(raw.encode("utf-8", errors="replace"))
    except ET.ParseError:
        cleaned = re.sub(r"^\s*<\?xml[^>]*\?>", "", raw, count=1)
        try:
            root = ET.fromstring(cleaned.encode("utf-8", errors="replace"))
        except ET.ParseError:
            return []
    items: list[dict] = []
    for node in root.iter():
        lname = _local(node.tag)
        if lname == "item":
            parsed = _rss_item(node, base_url)
        elif lname == "entry":
            parsed = _atom_entry(node, base_url)
        else:
            continue
        if parsed and parsed["url"].startswith(("http://", "https://")):
            items.append(parsed)
    return items
