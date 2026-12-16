"""Shared text, date, and serialization helpers (stdlib only)."""

from __future__ import annotations

import hashlib
import html
import json
import re
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from typing import Any

_WS_RE = re.compile(r"[ \t\f\v]+")
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_NL_RE = re.compile(r"\n{3,}")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso_now() -> str:
    return utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_from_dt(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_from_epoch(value: Any) -> str:
    try:
        ts = float(value)
    except (TypeError, ValueError):
        return ""
    if ts <= 0:
        return ""
    try:
        return iso_from_dt(datetime.fromtimestamp(ts, tz=timezone.utc))
    except (OverflowError, OSError, ValueError):
        return ""


_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$")


def norm_iso(value: Any) -> str:
    """Normalize dates from APIs into UTC ISO-8601 (or empty string)."""
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        return iso_from_epoch(value)
    text = str(value).strip()
    if not text:
        return ""
    if text.isdigit() and len(text) >= 9:
        return iso_from_epoch(text)
    if _ISO_RE.match(text):
        candidate = text.replace(" ", "T")
        if candidate.endswith("Z"):
            candidate = candidate[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(candidate)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return iso_from_dt(dt)
        except ValueError:
            pass
    # RFC 2822 dates (RSS) via email.utils
    try:
        from email.utils import parsedate_to_datetime

        dt = parsedate_to_datetime(text)
        if dt is not None:
            return iso_from_dt(dt)
    except Exception:
        pass
    return ""


def clean_plain(text: Any, max_chars: int | None = None, unescape: bool = True) -> str:
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    if unescape:
        try:
            text = html.unescape(text)
        except Exception:
            pass
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").replace("\u200b", "")
    text = _CTRL_RE.sub("", text)
    lines = [_WS_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = _MULTI_NL_RE.sub("\n\n", text).strip()
    if max_chars is not None and len(text) > max_chars:
        text = truncate(text, max_chars)
    return text


def clean_inline(text: Any, max_chars: int | None = None) -> str:
    value = clean_plain(text)
    value = re.sub(r"\s+", " ", value).strip()
    if max_chars is not None:
        value = truncate(value, max_chars, suffix="…")
    return value


def truncate(text: str, limit: int, suffix: str = "…") -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    budget = max(1, limit - len(suffix))
    cut = text[:budget]
    # Prefer a natural break in the last third of the budget.
    window = max(20, budget // 3)
    for sep in ("\n\n", "\n", ". ", " "):
        idx = cut.rfind(sep, budget - window, budget)
        if idx > 0:
            cut = cut[: idx + (1 if sep == ". " else 0)]
            break
    return cut.rstrip() + suffix


class _TextExtractor(HTMLParser):
    BLOCK_TAGS = {
        "address", "article", "aside", "blockquote", "dd", "div", "dl", "dt",
        "fieldset", "figcaption", "figure", "footer", "form", "h1", "h2", "h3",
        "h4", "h5", "h6", "header", "hr", "main", "nav", "ol", "p", "pre",
        "section", "table", "tbody", "thead", "tfoot", "tr", "ul",
    }
    SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe", "canvas", "select"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0
        self.pre_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag == "br":
            self.parts.append("\n")
        elif tag == "li":
            self.parts.append("\n• ")
        elif tag in ("td", "th"):
            self.parts.append("  ")
        elif tag == "pre":
            self.pre_depth += 1
            self.parts.append("\n")
        elif tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag.lower() == "br" and not self.skip_depth:
            self.parts.append("\n")
        elif tag.lower() == "hr" and not self.skip_depth:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            if self.skip_depth:
                self.skip_depth -= 1
            return
        if self.skip_depth:
            return
        if tag == "pre":
            self.pre_depth = max(0, self.pre_depth - 1)
            self.parts.append("\n")
        elif tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip_depth:
            return
        if self.pre_depth:
            self.parts.append(data.replace("\xa0", " "))
        else:
            self.parts.append(data)


def strip_html(raw: Any, max_chars: int | None = None) -> str:
    """Convert untrusted HTML to clean plain text without executing anything."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raw = str(raw)
    parser = _TextExtractor()
    try:
        parser.feed(raw)
        parser.close()
    except Exception:
        return clean_plain(raw, max_chars)
    text = "".join(parser.parts)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    text = _CTRL_RE.sub("", text)
    lines = [_WS_RE.sub(" ", line).strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = _MULTI_NL_RE.sub("\n\n", text).strip()
    if max_chars is not None:
        text = truncate(text, max_chars)
    return text


def split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Split simple YAML frontmatter from Markdown, returning top-level keys."""
    if not text:
        return {}, ""
    text = text.lstrip("\ufeff")
    stripped = text.lstrip()
    if not stripped.startswith("---"):
        return {}, text
    # Only a frontmatter fence if the first line is exactly ---
    first_line, _, rest = stripped.partition("\n")
    if first_line.strip() != "---":
        return {}, text
    lines = rest.splitlines()
    meta: dict[str, str] = {}
    end_idx = None
    for idx, line in enumerate(lines):
        if line.strip() == "---":
            end_idx = idx
            break
        if not line or line[0].isspace():
            continue  # nested YAML or blanks are ignored for metadata
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            continue
        key, value = m.group(1).lower(), m.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            quote = value[0]
            value = value[1:-1]
            if quote == '"':
                value = value.replace('\\"', '"').replace("\\\\", "\\")
        if value and value not in ("|", ">", "|-", ">-"):
            meta[key] = value
    if end_idx is None:
        return {}, text
    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


_JSX_LINE_RE = re.compile(r"^\s*</?[A-Z][A-Za-z0-9_.]*(?:\s[^>]*)?/?>\s*$")


def markdown_to_text(markdown: str) -> str:
    """Turn Markdown/JSX-flavoured docs into readable, searchable plain text."""
    if not markdown:
        return ""
    text = markdown.replace("\r\n", "\n").replace("\r", "\n")
    out_lines: list[str] = []
    in_fence = False
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            out_lines.append(line)
            continue
        if not stripped:
            out_lines.append("")
            continue
        if _JSX_LINE_RE.match(line) or stripped.startswith("import ") and " from " in stripped:
            continue
        if re.match(r"^\[\s*[^\]]+\]:\s+\S+", stripped):
            continue
        if re.match(r"^\|?[\s:|-]+\|?$", stripped) and "-" in stripped:
            continue
        if stripped in ("---", "***", "___"):
            out_lines.append("")
            continue
        # Strip common blockquote / heading / list markup.
        line = re.sub(r"^\s{0,3}#{1,6}\s+", "", line)
        line = re.sub(r"^\s{0,3}>\s?", "", line)
        line = re.sub(r"^(\s*)[*+-]\s+", r"\1• ", line)
        # Images then links.
        line = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", line)
        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        line = re.sub(r"<br\s*/?>", " ", line, flags=re.I)
        line = line.replace("`", "")
        out_lines.append(line)
    plain = "\n".join(out_lines)
    # Remove common boilerplate banners from agent-oriented docs.
    cleaned_lines: list[str] = []
    for line in plain.split("\n"):
        low = line.strip().lower()
        if not low:
            cleaned_lines.append(line)
            continue
        if low.startswith("[skip to content]") or low.startswith("skip to content"):
            continue
        if low == "documentation index" and len(low) < 120:
            continue
        if low.startswith("fetch the complete documentation index") or low.startswith("fetch the documentation index"):
            continue
        if low.startswith("use this file to discover all available pages") or low.startswith("use this page to discover"):
            continue
        if re.fullmatch(r"\[!(note|tip|important|warning|caution|info)\]", low):
            continue
        cleaned_lines.append(line)
    return clean_plain("\n".join(cleaned_lines), unescape=True)


_HTML_SNIFF_RE = re.compile(r"<(?:p|div|section|article|h[1-6]|ul|ol|li|br|table|a|pre|code|img|html|body)\b", re.I)


def rich_text_to_text(raw: Any, max_chars: int = 28000) -> str:
    """Convert HTML-ish or Markdown-ish long descriptions into plain text."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raw = str(raw)
    if len(raw) > 60000:
        raw = raw[:60000]
    if _HTML_SNIFF_RE.search(raw[:8000]):
        return strip_html(raw, max_chars=max_chars)
    return markdown_to_text(raw)[:max_chars]


def first_meaningful_paragraph(text: str, max_chars: int = 340) -> str:
    """Pick a clean summary paragraph from plain text or Markdown."""
    if not text:
        return ""
    lines = text.replace("\r\n", "\n").split("\n")
    paragraph: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if paragraph:
                break
            continue
        if stripped.startswith(("#", ">", "|", "```", "~~~", "![", "---")):
            if paragraph:
                break
            continue
        if _JSX_LINE_RE.match(line) or stripped.startswith("<") and stripped.endswith(">"):
            continue
        if re.match(r"^(import|export)\s", stripped):
            continue
        candidate = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", stripped)
        candidate = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", candidate)
        candidate = re.sub(r"^[*+-]\s+", "", candidate)
        candidate = candidate.replace("**", "").replace("`", "").strip()
        if not candidate or len(candidate) < 3:
            continue
        if candidate.startswith("http") and len(candidate.split()) <= 2:
            continue
        paragraph.append(candidate)
        if sum(len(x) for x in paragraph) > max_chars * 1.4:
            break
    joined = " ".join(paragraph)
    joined = re.sub(r"\s+", " ", joined).strip()
    if not joined:
        return ""
    return truncate(joined, max_chars, suffix="…")


def extract_markdown_title(body: str) -> str:
    for line in body.splitlines():
        m = re.match(r"^\s*#\s+(.+?)\s*#*\s*$", line)
        if m:
            return clean_inline(m.group(1), 240)
    return ""


def extract_html_title(raw: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", raw or "", flags=re.I | re.S)
    if not m:
        return ""
    return clean_inline(strip_html(m.group(1)), 240)


def norm_tags(tags: Any, limit: int = 12) -> list[str]:
    if tags is None:
        return []
    if isinstance(tags, str):
        tags = re.split(r"[,;\n]", tags)
    out: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        if tag is None:
            continue
        value = clean_inline(str(tag), 40).strip("# ").strip()
        if not value:
            continue
        value = re.sub(r"\s+", "-", value) if len(value) > 28 else value
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(value)
        if len(out) >= limit:
            break
    return out


_REL_RE = re.compile(r"(?:streamed\s+)?(\d+)\s+(second|minute|hour|day|week|month|year)s?\s+ago", re.I)


def approx_iso_from_relative(text: str, now: datetime | None = None) -> str:
    if not text:
        return ""
    m = _REL_RE.search(text)
    if not m:
        return ""
    n = int(m.group(1))
    unit = m.group(2).lower()
    days = {"second": 0, "minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}[unit] * n
    hours = n if unit == "hour" else 0
    minutes = n if unit == "minute" else 0
    base = now or utcnow()
    return iso_from_dt(base - timedelta(days=days, hours=hours, minutes=minutes))


_COUNT_RE = re.compile(r"([\d][\d,\.]*)\s*([KMB])?", re.I)


def parse_compact_number(text: Any) -> int:
    if text is None:
        return 0
    if isinstance(text, (int, float)):
        return int(text)
    m = _COUNT_RE.search(str(text).replace("\xa0", " "))
    if not m:
        return 0
    number = m.group(1).replace(",", "")
    suffix = (m.group(2) or "").upper()
    try:
        if suffix:
            # For compact numbers like 1.2M the dot is a decimal point.
            value = float(number if number.count(".") <= 1 else number.replace(".", ""))
            return int(value * {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[suffix])
        return int(float(number))
    except (ValueError, OverflowError):
        return 0


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_json(value: Any, *, pretty: bool = False) -> str:
    if pretty:
        return json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def atomic_write(path, data: bytes | str) -> None:
    from pathlib import Path

    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    if isinstance(data, str):
        tmp.write_text(data, encoding="utf-8")
    else:
        tmp.write_bytes(data)
    tmp.replace(target)
