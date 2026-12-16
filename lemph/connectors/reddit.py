"""Reddit connector — recent community posts via Arctic Shift, with PullPush fallback.

Reddit blocks anonymous JSON/RSS. Arctic Shift's Reddit archive returns recent
posts quickly for a date window; we sort that window by score locally. PullPush
is kept as a fallback for when Arctic Shift rate-limits a request.
"""

from __future__ import annotations

import time
from datetime import timedelta

from .. import http, pagefetch, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

ARCTIC_API = "https://arctic-shift.photon-reddit.com/api/posts/search"
PULLPUSH_API = "https://api.pullpush.io/reddit/search/submission/"
SUBREDDITS = ["programming", "technology", "selfhosted", "linux", "MachineLearning"]
QUICK_SUBREDDITS = ["programming", "selfhosted", "MachineLearning"]
WINDOW_DAYS = 21


def _record(item: dict) -> dict | None:
    post_id = str(item.get("id") or "")
    title = util.clean_plain(item.get("title") or "", unescape=True)
    if not post_id or not title:
        return None
    if item.get("over_18"):
        return None
    low_title = title.lower().strip()
    if low_title in ("[removed]", "[deleted]", "[ removed by moderator ]") or low_title.startswith("[removed by") or low_title.startswith("[ removed by"):
        return None
    subreddit = str(item.get("subreddit") or "")
    selftext = util.clean_plain(item.get("selftext") or "", max_chars=18000, unescape=True)
    if selftext in ("[removed]", "[deleted]"):
        selftext = ""
    score = int(item.get("score") or 0)
    comments = int(item.get("num_comments") or 0)
    author = str(item.get("author") or "")
    if author.lower() in ("[deleted]", "[removed]"):
        return None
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
    if not link_url.startswith("http") or link_url.startswith("https://www.reddit.com") or domain in ("reddit.com", "redd.it") and not domain == "i.redd.it":
        if domain in ("reddit.com", ""):
            link_url = ""
    if is_self:
        link_url = ""
    # For link posts, the result opens the actual linked article; the Reddit
    # thread stays in metadata (redditUrl) and tags.
    result_url = link_url if (link_url and not is_self) else reddit_url
    flair = util.clean_inline(item.get("link_flair_text") or "", 48)
    if selftext:
        summary = util.first_meaningful_paragraph(selftext, 340)
    else:
        summary = f"Reddit post in r/{subreddit} · {score:,} upvotes · {comments:,} comments."
    text_bits = []
    if selftext:
        text_bits.append(selftext)
    if link_url and not is_self:
        text_bits.append(f"Linked resource: {link_url}")
    if flair:
        text_bits.append(f"Flair: {flair}")
    tags = [subreddit, "reddit", "discussion" if is_self else "link"]
    if flair:
        tags.append(flair)
    meta = {
        "subreddit": subreddit,
        "permalink": permalink,
        "redditUrl": reddit_url,
        "domain": domain,
        "isSelf": is_self,
        "linkUrl": link_url,
        "flair": flair,
        "score": score,
        "comments": comments,
    }
    return make_record(
        "reddit",
        f"t3_{post_id}",
        title,
        result_url,
        summary=summary,
        text="\n\n".join(text_bits),
        author=author,
        published_at=created,
        tags=tags,
        metrics={"upvotes": score, "comments": comments},
        meta=meta,
    )


def _fetch_arctic(subreddit: str, limit: int, after_date: str) -> list[dict]:
    params = {"subreddit": subreddit, "limit": str(min(100, limit)), "sort": "desc", "after": after_date}
    url = http.with_query(ARCTIC_API, params)
    data = http.get_json(url, timeout=28, retries=0, accept="application/json, */*")
    items = data.get("data") if isinstance(data, dict) else None
    return [x for x in (items or []) if isinstance(x, dict)]


def _fetch_pullpush(subreddit: str, limit: int, after_epoch: int) -> list[dict]:
    params = {
        "subreddit": subreddit, "size": str(min(100, limit)), "sort": "desc",
        "sort_type": "score", "after": str(after_epoch),
    }
    url = http.with_query(PULLPUSH_API, params)
    data = http.get_json(url, timeout=24, retries=0, accept="application/json, */*")
    items = data.get("data") if isinstance(data, dict) else None
    return [x for x in (items or []) if isinstance(x, dict)]


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[ARCTIC_API, PULLPUSH_API])
    subs = QUICK_SUBREDDITS if quick else SUBREDDITS
    window = timedelta(days=WINDOW_DAYS)
    since = util.utcnow() - window
    after_date = since.strftime("%Y-%m-%d")
    after_epoch = int(since.timestamp())
    raw_limit = 100
    min_score = 5 if quick else 14
    for idx, subreddit in enumerate(subs):
        if idx > 0:
            time.sleep(2.0 if quick else 2.6)
        items: list[dict] = []
        last_error = ""
        # Arctic Shift is fast when warm but intermittently answers HTTP 422
        # ("Timeout. Maybe slow down a bit") under load. Retry with a growing
        # pause; a cold query usually succeeds within two or three attempts.
        attempts = 3 if quick else 4
        for attempt in range(attempts):
            try:
                items = _fetch_arctic(subreddit, raw_limit, after_date)
                if items:
                    break
            except Exception as exc:
                last_error = str(exc)[:130]
            if attempt + 1 < attempts:
                time.sleep(3.0 + attempt * 1.5)
        if not items:
            # Last resort: PullPush sorted by score. It can be slow, so one bounded attempt.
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
            result.errors.append(f"r/{subreddit}: no posts above score threshold")
    result.records.sort(key=lambda r: int((r.get("metrics") or {}).get("upvotes") or 0), reverse=True)
    if not result.records:
        raise RuntimeError("Reddit archive returned no posts: " + "; ".join(result.errors[:2]))
    _enrich_linked_pages(result, quick=quick)
    return result


def _enrich_linked_pages(result: ConnectorResult, *, quick: bool) -> None:
    """Attach the actual linked article text for top external-link posts."""
    cap = 8 if quick else 55
    by_url: dict[str, list[dict]] = {}
    targets: list[str] = []
    for record in result.records:
        meta = record.get("meta") or {}
        if meta.get("isSelf"):
            continue
        url = (meta.get("linkUrl") or record.get("url") or "").strip()
        if not url:
            continue
        if url in by_url:
            by_url[url].append(record)
            continue
        if len(targets) >= cap or not pagefetch.page_candidate(url):
            continue
        by_url[url] = [record]
        targets.append(url)
    if not targets:
        return
    result.endpoints.append("external linked pages")
    pages, _errors = safe_parallel(targets, lambda u: pagefetch.fetch_page(u, timeout=8.0), workers=8)
    failed = 0
    for url, page in zip(targets, pages):
        if page and page.get("ok"):
            for record in by_url[url]:
                pagefetch.apply_page(record, page)
        else:
            failed += 1
    if failed:
        result.errors.append(f"{failed} of {len(targets)} linked pages unavailable")
