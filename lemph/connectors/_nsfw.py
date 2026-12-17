"""Shared safety filter and record builder for adult video sources.

Connectors use curated search terms and reject titles/tags that reference
prohibited themes (minors, incest, non-consent, bestiality, extreme content).
Every record is marked NSFW so the server filters it from ordinary searches.
"""

from __future__ import annotations

import html
import re

from .. import util
from ..normalize import make_record

SAFE_QUERIES = ("amateur", "couples", "lingerie", "massage")

_BLOCKED_RE = re.compile(
    r"\b(?:"
    r"teen|teens|teenager|teenagers|underage|minor|minors|child|children|kid|kids|"
    r"loli|lolicon|shota|schoolgirl|schoolgirls|schoolboy|schoolboys|school|preteen|preteens|"
    r"incest|stepmom|stepmoms|stepdad|stepdads|stepsis|stepsister|stepsisters|stepbrother|stepbrothers|"
    r"stepson|stepdaughter|step|mom|moms|mommy|milf|milfs|dad|dads|daddy|sister|sisters|"
    r"brother|brothers|daughter|daughters|son|sons|aunt|uncle|cousin|grandma|grandpa|family|taboo|"
    r"rape|raped|raping|forced|noncon|non-con|drugged|drug|drugs|drunk|unconscious|sleeping|"
    r"somnophilia|hypnotized|hypno|mind control|bdsm|bondage|whipping|spanking|"
    r"bestial|bestiality|beastiality|zoophile|animal|animals|dog|dogs|horse|horses|beast|"
    r"snuff|gore|blood|bloody|vomit|scat|pee|piss|torture|pain|abuse|strangle|strangled|"
    r"choke|choked|choking|kidnap|kidnapped|captive|prison|slave|slavery|necrophilia|dead|corpse|"
    r"hidden|voyeur|spy|creep|upskirt|downblouse|peeping|grope|molest|"
    r"sfw|hentai|anime|cartoon|deepfake|deepfakes|ai porn|mega folder|telegram|whatsapp|snapchat"
    r")\b",
    re.I,
)

MAX_RECORDS = 48


def queries(quick: bool) -> list[str]:
    count = 1 if quick else 3
    return list(SAFE_QUERIES[:count])


def is_safe(*values: object) -> bool:
    text = " ".join(html.unescape(str(value or "")) for value in values)
    return bool(text.strip()) and not _BLOCKED_RE.search(text)


def slug_title(slug: object) -> str:
    raw = html.unescape(str(slug or "")).strip("/")
    words = [part for part in re.split(r"[-_]+", raw) if part]
    return " ".join(word[:1].upper() + word[1:] for word in words)[:240]


def parse_iso_duration(value: object) -> int:
    raw = str(value or "").strip().upper()
    if not raw.startswith("P"):
        return 0
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?", raw)
    if not match:
        return 0
    days, hours, minutes, seconds = match.groups()
    total = int(days or 0) * 86400 + int(hours or 0) * 3600 + int(minutes or 0) * 60
    return total + int(float(seconds or 0))


def clean_title(value: object) -> str:
    return util.clean_plain(html.unescape(str(value or "")), max_chars=260, unescape=False)


def clean_thumb(value: object) -> str:
    raw = html.unescape(str(value or "")).strip()
    if raw.startswith("//"):
        raw = "https:" + raw
    if not raw.startswith(("http://", "https://")):
        return ""
    return util.clean_inline(raw, 900)


def parse_duration(value: object) -> int:
    """Return seconds from formats like '12:34', '1:02:03', '8 min', '12min'."""
    if value is None:
        return 0
    if isinstance(value, (int, float)):
        return max(0, int(value))
    raw = str(value).strip().lower()
    if not raw:
        return 0
    if re.fullmatch(r"\d+(?:\.\d+)?", raw):
        return max(0, int(float(raw)))
    clock = re.match(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", raw)
    if clock:
        a, b, c = clock.groups()
        if c is not None:
            return int(a) * 3600 + int(b) * 60 + int(c)
        return int(a) * 60 + int(b)
    hours = re.search(r"(\d+)\s*h", raw)
    mins = re.search(r"(\d+)\s*m(?:in)?", raw)
    secs = re.search(r"(\d+)\s*s(?:ec)?", raw)
    return (int(hours.group(1)) * 3600 if hours else 0) + (int(mins.group(1)) * 60 if mins else 0) + (int(secs.group(1)) if secs else 0)


def format_duration(seconds: object) -> str:
    try:
        total = max(0, int(float(seconds or 0)))
    except (TypeError, ValueError):
        return ""
    if not total:
        return ""
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def _clean_tags(values: object) -> list[str]:
    if not isinstance(values, (list, tuple, set)):
        return []
    out: list[str] = []
    for value in values:
        tag = util.clean_inline(html.unescape(str(value or "")), 36).strip(" ,.-_")
        if not tag:
            continue
        low = tag.lower()
        if low in out or _BLOCKED_RE.search(tag):
            continue
        out.append(tag)
    return out


def video_record(
    source: str,
    external_id: str,
    title: str,
    url: str,
    *,
    site: str,
    query: str = "",
    author: str = "",
    tags: object = None,
    views: int = 0,
    rating: float | None = None,
    duration: str = "",
    duration_seconds: int = 0,
    published_at: str = "",
    thumbnail: str = "",
    summary: str = "",
) -> dict | None:
    """Build a normalized NSFW video record, or None when filtered."""
    clean = clean_title(title)
    link = str(url or "").strip()
    author = util.clean_inline(html.unescape(str(author or "")), 120)
    if not clean or not link.startswith(("http://", "https://")):
        return None
    tag_list = _clean_tags(tags)
    if not is_safe(clean, author, " ".join(tag_list)):
        return None
    seconds = int(duration_seconds or parse_duration(duration))
    dur_text = format_duration(seconds) or util.clean_inline(duration, 12)
    thumb = clean_thumb(thumbnail)
    views = max(0, int(views or 0))
    metrics: dict[str, object] = {}
    if views:
        metrics["views"] = views
    if rating is not None:
        try:
            metrics["rating"] = round(float(rating), 2)
        except (TypeError, ValueError):
            pass
    base_tags = ["nsfw", "18+", site, "video"]
    if query:
        base_tags.append(query)
    if author:
        base_tags.append(author)
    base_tags.extend(tag_list)
    meta = {
        "nsfw": True,
        "site": site,
        "media": "video",
        "duration": dur_text,
        "durationSeconds": seconds,
    }
    if thumb:
        meta["thumbnail"] = thumb
    desc_bits = [f"Video on {site}"]
    if author:
        desc_bits.append(f"by {author}")
    if dur_text:
        desc_bits.append(dur_text)
    if views:
        desc_bits.append(f"{views:,} views")
    if tag_list:
        desc_bits.append("Tags: " + ", ".join(tag_list[:8]))
    clean_summary = util.clean_inline(summary or " · ".join(desc_bits), 460)
    if not is_safe(clean_summary):
        clean_summary = util.clean_inline(f"Video on {site}", 460)
    text_lines = [f"Video on {site}."]
    if author:
        text_lines.append(f"Creator: {author}.")
    if dur_text:
        text_lines.append(f"Duration: {dur_text}.")
    if views:
        text_lines.append(f"Views: {views:,}.")
    if tag_list:
        text_lines.append("Tags: " + ", ".join(tag_list) + ".")
    return make_record(
        source,
        external_id,
        clean,
        link,
        summary=clean_summary,
        text="\n".join(text_lines),
        author=author or site,
        published_at=util.norm_iso(published_at),
        tags=base_tags,
        metrics=metrics,
        meta=meta,
    )


def finish(result, errors: list[str] | None = None, *, limit: int | None = None):
    """Attach errors, cap the result set, and fail when nothing was collected."""
    if errors:
        result.errors.extend(errors)
    cap = MAX_RECORDS if limit is None else max(0, int(limit))
    if len(result.records) > cap:
        result.records = result.records[:cap]
    if not result.records:
        detail = "; ".join(result.errors[:3]) or "no eligible records"
        raise RuntimeError("No safe videos returned: " + detail)
    return result
