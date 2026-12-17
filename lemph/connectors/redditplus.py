"""Reddit Communities connector — additional community posts via Arctic Shift.

Posts are marked as restricted in the index so ordinary searches stay filtered;
they appear only when a query explicitly asks for this content. Titles are
screened for prohibited themes before indexing.
"""

from __future__ import annotations

import html
import re
import time
from datetime import timedelta

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult
from .reddit import ARCTIC_API, PULLPUSH_API, _fetch_arctic, _fetch_pullpush

SUBREDDITS = [
    "gonewild",
    "RealGirls",
    "AsiansGoneWild",
    "PetiteGoneWild",
    "BustyPetite",
    "NSFW_GIF",
    "altgonewild",
]
QUICK_SUBREDDITS = SUBREDDITS[:2]
WINDOW_DAYS = 21
_BLOCKED_TITLE = re.compile(
    r"\b(?:teen|teenager|underage|minor|child|kid|kids|loli|shota|schoolgirl|schoolboy|preteen|incest|stepmom|stepdad|stepsister|stepbrother|mom|dad|sister|brother|rape|forced|noncon|drugged|unconscious|bestial|zoophile|animal)\b",
    re.I,
)
_BLOCKED_TEXT = _BLOCKED_TITLE


def _clean_thumb(item: dict, link_url: str) -> str:
    thumb = html.unescape(str(item.get("thumbnail") or "")).strip()
    if thumb.startswith("//"):
        thumb = "https:" + thumb
    if thumb.startswith("/"):
        thumb = "https://www.reddit.com" + thumb
    if thumb.lower() in ("", "self", "default", "nsfw", "spoiler", "image"):
        thumb = ""
    if not thumb.startswith(("http://", "https://")):
        thumb = ""
    if not thumb and link_url.startswith("https://i.redd.it/"):
        thumb = link_url
    if not thumb:
        preview = item.get("preview")
        if isinstance(preview, dict):
            images = preview.get("images")
            if isinstance(images, list) and images and isinstance(images[0], dict):
                source = images[0].get("source")
                if isinstance(source, dict):
                    candidate = html.unescape(str(source.get("url") or "")).strip()
                    if candidate.startswith(("http://", "https://")):
                        thumb = candidate
    return util.clean_inline(thumb, 900)


def _record(item: dict) -> dict | None:
    if not item.get("over_18"):
        return None
    post_id = str(item.get("id") or "")
    title = util.clean_plain(item.get("title") or "", max_chars=260, unescape=True)
    if not post_id or not title:
        return None
    low = title.lower().strip()
    if low.startswith("[removed") or low.startswith("[deleted"):
        return None
    if _BLOCKED_TITLE.search(title):
        return None
    subreddit = str(item.get("subreddit") or "")
    selftext = util.clean_plain(item.get("selftext") or "", max_chars=6000, unescape=True)
    if selftext in ("[removed]", "[deleted]"):
        selftext = ""
    if selftext and _BLOCKED_TEXT.search(selftext):
        return None
    author = str(item.get("author") or "")
    if author.lower() in ("[deleted]", "[removed]", ""):
        return None
    score = int(item.get("score") or 0)
    comments = int(item.get("num_comments") or 0)
    permalink = str(item.get("permalink") or "")
    if permalink.startswith("http"):
        reddit_url = permalink
    elif permalink:
        reddit_url = "https://www.reddit.com" + (permalink if permalink.startswith("/") else "/" + permalink)
    else:
        reddit_url = f"https://www.reddit.com/r/{subreddit}/comments/{post_id}/"
    created = util.iso_from_epoch(item.get("created_utc"))
    domain = str(item.get("domain") or "")
    is_self = bool(item.get("is_self")) or domain.startswith("self.")
    if domain.startswith("self."):
        domain = "reddit.com"
    link_url = str(item.get("url") or "").strip()
    if not link_url.startswith(("http://", "https://")):
        link_url = ""
    if is_self:
        link_url = ""
    flair = util.clean_inline(item.get("link_flair_text") or "", 340)
    summary = f"Post in r/{subreddit} · {score:,} upvotes · {comments:,} comments."
    bits = [f"Post from r/{subreddit}."]
    if selftext:
        bits.append(selftext)
    elif link_url:
        bits.append(f"Linked media: {link_url}")
    if flair:
        bits.append(f"Flair: {flair}")
    tags = [subreddit, "reddit", "nsfw", "18+"]
    if selftext:
        tags.append("text")
    if link_url:
        tags.append("media")
    if flair:
        tags.append(flair)
    meta = {
        "nsfw": True,
        "subreddit": subreddit,
        "permalink": permalink,
        "redditUrl": reddit_url,
        "domain": domain,
        "isSelf": is_self,
        "linkUrl": link_url,
        "flair": flair,
        "score": score,
        "comments": comments,
        "thumbnail": _clean_thumb(item, link_url),
    }
    return make_record(
        "redditplus",
        "t3_" + post_id,
        title,
        reddit_url,
        summary=summary,
        text="\n\n".join(bits),
        author=author,
        published_at=created,
        tags=tags,
        metrics={"upvotes": score, "comments": comments},
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[ARCTIC_API, PULLPUSH_API])
    subs = QUICK_SUBREDDITS if quick else SUBREDDITS
    since = util.utcnow() - timedelta(days=WINDOW_DAYS)
    after_date = since.strftime("%Y-%m-%d")
    after_epoch = int(since.timestamp())
    min_score = 3 if quick else 5
    raw_limit = 100
    for idx, subreddit in enumerate(subs):
        if idx > 0:
            time.sleep(2.0 if quick else 2.8)
        items: list[dict] = []
        last_error = ""
        attempts = 3 if quick else 4
        for attempt in range(attempts):
            try:
                items = _fetch_arctic(subreddit, raw_limit, after_date)
                if items:
                    break
            except Exception as exc:
                last_error = str(exc)[:130]
            if attempt + 1 < attempts:
                time.sleep(3.0 + attempt * 1.6)
        if not items:
            try:
                items = _fetch_pullpush(subreddit, raw_limit, after_epoch)
            except Exception as exc:
                last_error = (last_error + " / " if last_error else "") + str(exc)[:110]
        if not items:
            result.errors.append(f"r/{subreddit}: {last_error or 'empty archive response'}")
            continue
        kept = 0
        for item in items:
            try:
                if int(item.get("score") or 0) < min_score:
                    continue
                record = _record(item)
            except Exception as exc:
                result.errors.append(f"post: {str(exc)[:100]}")
                continue
            if record:
                result.records.append(record)
                kept += 1
        if not kept:
            result.errors.append(f"r/{subreddit}: no eligible posts above score threshold")
    result.records.sort(key=lambda r: int((r.get("metrics") or {}).get("upvotes") or 0), reverse=True)
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("Reddit Communities archive returned no posts: " + "; ".join(result.errors[:3]))
    return result
