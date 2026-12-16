"""YouTube connector — public search, channel RSS, and actual watch pages.

Videos keep their real metadata (thumbnail, duration, embed URL) and the top
videos by popularity also have their actual watch page fetched for the full
description, exact publish date, keywords, and playability state. The Lemph UI
uses that to show video cards and play videos inside the preview drawer.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

QUERIES = [
    "python tutorial", "javascript tutorial", "typescript tutorial", "rust programming",
    "linux tutorial", "docker tutorial", "kubernetes explained", "system design",
    "machine learning", "large language models", "claude ai", "openai chatgpt",
    "next.js vercel", "cloudflare workers", "web development", "database tutorial",
    "git tutorial", "cybersecurity", "self hosted", "neural networks",
    "best laptop", "iphone review", "wireless headphones", "home workout",
    "easy recipes", "healthy recipes", "cooking tutorial", "baking recipes",
    "travel guide", "japan travel", "budget travel", "gaming setup",
    "space documentary", "space news", "science explained", "history documentary",
    "productivity tips", "movie trailer", "new movies", "movie review",
    "music theory", "guitar tutorial", "piano tutorial", "drawing tutorial",
    "photoshop tutorial", "video editing", "excel tutorial", "data science",
    "python projects", "web design", "mobile app development", "android development",
    "game development", "blender tutorial", "pc build", "tech review",
    "smartphone review", "personal finance", "investing basics", "football highlights",
    "basketball highlights", "chess tutorial", "english speaking", "study tips",
    "photography tips", "gardening tips", "diy home repair", "woodworking",
    "ai agents", "homelab", "linux desktop", "web scraping", "deep learning",
    "iphone tips", "electric cars", "japanese cooking", "solo travel",
    "meal prep", "nba highlights", "f1 highlights", "lofi hip hop",
    "book review", "philosophy explained", "economics explained", "history of rome",
    "cybersecurity basics",
    "ai news", "open source software", "java tutorial", "c++ tutorial",
    "sql tutorial", "mobile app development", "vegetarian recipes",
    "quick recipes", "budget travel", "europe travel", "space science",
    "health tips", "home improvement", "gardening tips and ideas",
    "movie news", "tv show review", "video game review", "indie games",
    "classical music", "guitar lesson", "fitness workout", "personal finance tips",
]
QUICK_QUERIES = ["python tutorial", "machine learning", "claude ai", "docker tutorial"]
CHANNELS = [
    ("Fireship", "UCsBjURrPoezykLs9EqgamOA"),
    ("freeCodeCamp.org", "UC8butISFwT-Wl7EV0hUK0BQ"),
    ("3Blue1Brown", "UCYO_jab_esuFRV4b17AJtAw"),
    ("Computerphile", "UC9-y-6csu5WGm29I7JiwpnA"),
    ("Veritasium", "UCHnyfMqiRRG1u-2MsSQLbXA"),
    ("MIT OpenCourseWare", "UCEBb1b_L6zDS3xTUrIALZOw"),
    ("Kurzgesagt – In a Nutshell", "UCJ0-OtVpF0wOKEqT2Z1HEtA"),
    ("TED", "UCAuUUnT6oDeKwE6v1NGQxug"),
    ("TED-Ed", "UCsooa4yRKGN_zEE8iknghZA"),
    ("NASA", "UCLA_DiR1FfKNvjuUpBHmylQ"),
    ("National Geographic", "UCpVm7bg6pXKo1Pr6k5kxG9A"),
    ("Marques Brownlee", "UCBJycsmduvYEL83R_U4JriQ"),
    ("CrashCourse", "UCX6b17PVsYBQ0ip5gyeme-Q"),
    ("Mrwhosetheboss", "UCMiJRAwDNSNzuYeN2uWa0pA"),
    ("Linus Tech Tips", "UCXuqSBlHAE6Xw-yeJA0Tunw"),
    ("Mark Rober", "UC6107grRI4m0o2-emgoDnAA"),
    ("Vsauce", "UC6nSFpj9HTCZ5t-N3Rm3-HA"),
    ("Tom Scott", "UCBa659QWEk1AI4Tg--mrJ2A"),
    ("Babish Culinary Universe", "UCJHA_jMfCvEnv-3kRjTCQXw"),
    ("Bon Appétit", "UCbpMy0Fg74eXXkvxJrtEn3w"),
    ("NPR Music", "UC5iLnYoF4Ryb63YdGD9RfWQ"),
    ("Vox", "UCLXo7UDZvByw2ixzpQCufnA"),
    ("PBS Space Time", "UC7_gcs09iThXybpVgjHZ_7g"),
    ("The Verge", "UCddiUEpeqJcYeBxX1IVBKvQ"),
    ("DW Documentary", "UCW39zufHfsuGgpLviKh297Q"),
]
NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}
_NON_LATIN_RE = re.compile(r"[\u0400-\u052f\u0590-\u06ff\u0900-\u097f\u0e00-\u0e7f\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def _latin_title(title: str) -> bool:
    """Keep Latin-script results so the English query shelf stays coherent."""
    return not _NON_LATIN_RE.search(title or "")


def _extract_object(html: str, pattern: str):
    """Find a JS variable assignment matching pattern and decode its JSON object."""
    match = re.search(pattern, html)
    if not match:
        return None
    start = html.find("{", match.start())
    if start < 0:
        return None
    depth = 0
    in_string = False
    quote = ""
    escape = False
    for idx in range(start, len(html)):
        ch = html[idx]
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == quote:
                in_string = False
            continue
        if ch in ('"', "'"):
            in_string = True
            quote = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(html[start : idx + 1])
                except Exception:
                    return None
    return None


def _runs_text(node) -> str:
    if not isinstance(node, dict):
        return ""
    if "simpleText" in node:
        return str(node.get("simpleText") or "")
    return "".join(str(r.get("text") or "") for r in (node.get("runs") or []) if isinstance(r, dict))


def _duration_seconds(text: str) -> int:
    if not text:
        return 0
    parts = str(text).strip().split(":")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return 0
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return 0


def _format_duration(seconds: int) -> str:
    seconds = max(0, int(seconds or 0))
    if seconds <= 0:
        return ""
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _parse_search_html(html: str) -> list[dict]:
    data = _extract_object(html, r"ytInitialData\s*=\s*\{")
    if not isinstance(data, dict):
        return []
    videos: list[dict] = []

    def walk(node) -> None:
        if isinstance(node, dict):
            if "videoRenderer" in node and isinstance(node["videoRenderer"], dict):
                v = node["videoRenderer"]
                title = _runs_text(v.get("title"))
                vid = v.get("videoId") or ""
                if title and _VIDEO_ID_RE.match(vid) and _latin_title(title):
                    owner_node = v.get("ownerText") or v.get("longBylineText") or {}
                    owner_runs = owner_node.get("runs") or []
                    channel = ""
                    channel_id = ""
                    if owner_runs and isinstance(owner_runs[0], dict):
                        channel = owner_runs[0].get("text") or ""
                        try:
                            channel_id = owner_runs[0]["navigationEndpoint"]["browseEndpoint"]["browseId"]
                        except Exception:
                            channel_id = ""
                    description = ""
                    snippets = v.get("detailedMetadataSnippets") or []
                    if snippets and isinstance(snippets[0], dict):
                        description = _runs_text(snippets[0].get("snippetText"))
                    if not description:
                        description = _runs_text(v.get("descriptionSnippet"))
                    published_text = _runs_text(v.get("publishedTimeText"))
                    views_node = v.get("viewCountText") or v.get("shortViewCountText") or {}
                    views_text = _runs_text(views_node)
                    length_text = _runs_text(v.get("lengthText"))
                    thumb = ""
                    thumbs = (v.get("thumbnail") or {}).get("thumbnails") or []
                    if thumbs and isinstance(thumbs[-1], dict):
                        thumb = thumbs[-1].get("url") or ""
                    videos.append({
                        "videoId": vid,
                        "title": title,
                        "channel": channel,
                        "channelId": channel_id,
                        "description": description,
                        "publishedText": published_text,
                        "publishedAt": util.approx_iso_from_relative(published_text),
                        "viewsText": views_text,
                        "views": util.parse_compact_number(views_text),
                        "length": length_text,
                        "thumbnail": thumb,
                    })
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(data)
    return videos


def _parse_player_data(data: dict | None, *, from_api: bool = False) -> dict | None:
    if not isinstance(data, dict):
        return None
    details = data.get("videoDetails") or {}
    video_id = details.get("videoId") or ""
    if not video_id or not _VIDEO_ID_RE.match(video_id):
        return None
    micro = ((data.get("microformat") or {}).get("playerMicroformatRenderer") or {})
    playability = (data.get("playabilityStatus") or {}).get("status") or ""
    try:
        views = int(details.get("viewCount") or 0)
    except (TypeError, ValueError):
        views = 0
    try:
        length_seconds = int(details.get("lengthSeconds") or 0)
    except (TypeError, ValueError):
        length_seconds = 0
    keywords = [str(k) for k in (details.get("keywords") or []) if str(k).strip()]
    description = util.clean_plain(details.get("shortDescription") or "", max_chars=14000, unescape=False)
    published = micro.get("publishDate") or micro.get("uploadDate") or ""
    playable = bool(details.get("videoId")) and playability in ("OK", "LIVE_STREAM", "LIVE_STREAM_OFFLINE")
    if from_api and details.get("videoId") and playability == "UNPLAYABLE":
        # The innerTube public player endpoint can report a reload hint even
        # when the video details are complete; keep normal videos playable.
        playable = True
    return {
        "videoId": video_id,
        "title": util.clean_plain(details.get("title") or "", unescape=True),
        "channel": util.clean_inline(details.get("author") or micro.get("ownerChannelName") or "", 120),
        "channelId": details.get("channelId") or "",
        "description": description,
        "views": views,
        "lengthSeconds": length_seconds,
        "publishedAt": util.norm_iso(published),
        "keywords": keywords[:14],
        "category": util.clean_inline(micro.get("category") or "", 60),
        "playable": playable,
        "pageFetched": True,
    }


def _parse_watch_html(html: str) -> dict | None:
    data = _extract_object(html, r"ytInitialPlayerResponse\s*=\s*\{")
    return _parse_player_data(data)


_INNERTUBE_CACHE: dict[str, str] = {}


def _extract_innertube_config(html: str) -> dict[str, str]:
    api = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html or "")
    version = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html or "")
    visitor_match = re.search(r'"visitorData":"([^"]+)"', html or "")
    visitor = ""
    if visitor_match:
        try:
            visitor = json.loads('"' + visitor_match.group(1) + '"')
        except Exception:
            visitor = visitor_match.group(1)
    if not api or not version:
        return {}
    return {
        "apiKey": api.group(1),
        "clientVersion": version.group(1),
        "visitorData": visitor,
    }


def _innertube_config() -> dict[str, str]:
    if _INNERTUBE_CACHE.get("apiKey"):
        return dict(_INNERTUBE_CACHE)
    try:
        html = http.get_text(
            "https://www.youtube.com/results?search_query=python+tutorial&hl=en&gl=US",
            timeout=25, retries=1, max_bytes=2_500_000, ua=http.BROWSER_UA,
            headers={"Accept-Language": "en-US,en;q=0.9"},
            accept="text/html,application/xhtml+xml,*/*",
        )
        config = _extract_innertube_config(html)
        if config:
            _INNERTUBE_CACHE.update(config)
        return config
    except Exception:
        return {}


def _youtubei_post(path: str, payload: dict, config: dict[str, str]) -> dict | None:
    if not config or not config.get("apiKey"):
        return None
    url = f"https://www.youtube.com/youtubei/v1/{path}?key={http.quote(config['apiKey'])}&prettyPrint=false"
    headers = {
        "Content-Type": "application/json",
        "Origin": "https://www.youtube.com",
        "Referer": "https://www.youtube.com/",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if config.get("visitorData"):
        headers["X-Goog-Visitor-Id"] = config["visitorData"]
    try:
        response = http.request(
            url, method="POST", data=json.dumps(payload).encode("utf-8"),
            headers=headers, timeout=25, retries=2, ua=http.BROWSER_UA, accept="application/json, */*",
        )
        data = response.json()
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def _innertube_context(config: dict[str, str]) -> dict:
    client = {
        "clientName": "WEB",
        "clientVersion": config.get("clientVersion") or "2.20261214.11.00",
        "hl": "en",
        "gl": "US",
    }
    if config.get("visitorData"):
        client["visitorData"] = config["visitorData"]
    return {"client": client}


def _fetch_watch_innertube(video_id: str, config: dict[str, str]) -> dict | None:
    data = _youtubei_post(
        "player",
        {"context": _innertube_context(config), "videoId": video_id, "contentCheckOk": True, "racyCheckOk": True},
        config,
    )
    return _parse_player_data(data, from_api=True)


def _fetch_comments_innertube(video_id: str, config: dict[str, str], limit: int = 6) -> list[dict]:
    data = _youtubei_post("next", {"context": _innertube_context(config), "videoId": video_id}, config)
    if not data:
        return []
    comments = _parse_comments_payload(data, limit=limit)
    if comments:
        return comments
    serialized = json.dumps(data)
    section_index = serialized.find('"comment-item-section"')
    if section_index < 0:
        return []
    segment = serialized[max(0, section_index - 4000) : section_index]
    tokens = re.findall(r'"continuationCommand":\s*\{"token":\s*"([^"]+)"', segment)
    if not tokens:
        return []
    try:
        token = json.loads('"' + tokens[-1] + '"')
    except Exception:
        return []
    continuation = _youtubei_post("next", {"context": _innertube_context(config), "continuation": token}, config)
    return _parse_comments_payload(continuation or {}, limit=limit)


def _parse_comments_payload(data: dict, limit: int = 8) -> list[dict]:
    comments: list[dict] = []
    seen: set[str] = set()
    framework = data.get("frameworkUpdates") if isinstance(data, dict) else None
    batch = framework.get("entityBatchUpdate") if isinstance(framework, dict) else None
    mutations = batch.get("mutations") if isinstance(batch, dict) else []
    for mutation in mutations or []:
        if not isinstance(mutation, dict):
            continue
        payload = mutation.get("payload") if isinstance(mutation.get("payload"), dict) else {}
        entity = payload.get("commentEntityPayload")
        if not isinstance(entity, dict):
            continue
        properties = entity.get("properties") if isinstance(entity.get("properties"), dict) else {}
        content_node = properties.get("content")
        if isinstance(content_node, dict):
            content = str(content_node.get("content") or "")
        else:
            content = str(content_node or "")
        text = util.clean_plain(content, max_chars=600, unescape=False)
        if not text or text in seen:
            continue
        author = entity.get("author") if isinstance(entity.get("author"), dict) else {}
        display_name = util.clean_inline(author.get("displayName") or "Viewer", 80)
        published = util.clean_inline(properties.get("publishedTime") or "", 40)
        seen.add(text)
        comments.append({"author": display_name, "text": text, "published": published})
        if len(comments) >= limit:
            break
    return comments


def _fetch_comments(video_id: str, watch_html: str, limit: int = 8) -> list[dict]:
    api_match = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', watch_html or "")
    version_match = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', watch_html or "")
    section_index = (watch_html or "").find('"sectionIdentifier":"comment-item-section"')
    if not api_match or not version_match or section_index < 0:
        return []
    segment = watch_html[max(0, section_index - 2600) : section_index]
    tokens = re.findall(r'"continuationCommand":\{"token":"([^"]+)"', segment)
    if not tokens:
        return []
    try:
        token = json.loads('"' + tokens[-1] + '"')
    except Exception:
        return []
    payload = {
        "context": {
            "client": {
                "clientName": "WEB",
                "clientVersion": version_match.group(1),
                "hl": "en",
                "gl": "US",
            }
        },
        "continuation": token,
    }
    try:
        response = http.request(
            f"https://www.youtube.com/youtubei/v1/next?key={api_match.group(1)}&prettyPrint=false",
            method="POST",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Origin": "https://www.youtube.com",
                "Referer": f"https://www.youtube.com/watch?v={video_id}",
                "Accept-Language": "en-US,en;q=0.9",
            },
            timeout=25,
            retries=1,
            ua=http.BROWSER_UA,
            accept="application/json, */*",
        )
        return _parse_comments_payload(response.json(), limit=limit)
    except Exception:
        return []


def _fetch_watch(target) -> dict | None:
    config: dict[str, str] = {}
    if isinstance(target, tuple):
        if len(target) >= 3:
            video_id, with_comments, config = target[0], target[1], target[2] or {}
        else:
            video_id, with_comments = target[0], target[1]
    else:
        video_id, with_comments = target, False
    if not config:
        config = _innertube_config()
    info = _fetch_watch_innertube(video_id, config) if config else None
    if info and info.get("title"):
        if with_comments:
            info["comments"] = _fetch_comments_innertube(video_id, config, limit=6)
        return info
    # Fallback for environments where the innerTube endpoint is unavailable.
    url = f"https://www.youtube.com/watch?v={http.quote(video_id)}&hl=en&gl=US"
    try:
        html = http.get_text(
            url, timeout=25, retries=1, max_bytes=2_900_000, ua=http.BROWSER_UA,
            headers={"Accept-Language": "en-US,en;q=0.9"},
            accept="text/html,application/xhtml+xml,*/*",
        )
    except Exception:
        return None
    info = _parse_watch_html(html)
    if info and (info.get("description") or info.get("title")):
        if with_comments:
            info["comments"] = _fetch_comments(video_id, html, limit=6)
        return info
    return None


def _video_record(video: dict, query: str = "", *, page_fetched: bool = False, source_feed: str = "search") -> dict:
    vid = video["videoId"]
    channel = util.clean_inline(video.get("channel") or "", 120)
    description = util.clean_plain(video.get("description") or "", max_chars=14000)
    views = int(video.get("views") or 0)
    length_seconds = int(video.get("lengthSeconds") or 0) or _duration_seconds(video.get("length") or "")
    length_text = _format_duration(length_seconds) or (video.get("length") or "")
    keywords = [str(k) for k in (video.get("keywords") or []) if str(k).strip()]
    category = util.clean_inline(video.get("category") or "", 60)
    comments = [
        {
            "author": util.clean_inline(c.get("author") or "Viewer", 80),
            "text": util.clean_plain(c.get("text") or "", max_chars=600, unescape=False),
            "published": util.clean_inline(c.get("published") or "", 40),
        }
        for c in (video.get("comments") or [])
        if isinstance(c, dict) and c.get("text")
    ][:6]
    watch_url = f"https://www.youtube.com/watch?v={vid}"
    embed_url = f"https://www.youtube-nocookie.com/embed/{vid}"
    thumbnail = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
    bits = []
    if description:
        bits.append(description)
    if channel:
        bits.append(f"Channel: {channel}")
    if length_text:
        bits.append(f"Duration: {length_text}")
    if video.get("publishedText"):
        bits.append(f"Published: {video['publishedText']}")
    if category:
        bits.append(f"Category: {category}")
    if keywords:
        bits.append("Keywords: " + ", ".join(keywords[:12]))
    if comments:
        bits.append(
            "Top comments:\n"
            + "\n".join(f"- {c['author']}: {c['text']}" for c in comments)
        )
    bits.append(f"Watch: {watch_url}")
    summary = util.first_meaningful_paragraph(description, 360)
    if not summary:
        summary = description[:340] if description else (
            f"YouTube video by {channel or 'a creator'}" + (f" on {query}." if query else ".")
        )
    # Never index the discovery query as a tag: it makes every video for that
    # query look like a keyword match. The query stays in metadata only.
    tags = [channel, category, "youtube", "video", *keywords[:8]]
    meta = {
        "videoId": vid,
        "channelId": video.get("channelId") or "",
        "channel": channel,
        "thumbnail": thumbnail,
        "duration": length_text,
        "durationSeconds": length_seconds,
        "length": video.get("length") or length_text,
        "publishedText": video.get("publishedText") or "",
        "viewsText": video.get("viewsText") or (f"{views:,} views" if views else ""),
        "searchQuery": query,
        "keywords": keywords[:12],
        "category": category,
        "playable": bool(video.get("playable", True)),
        "pageFetched": bool(page_fetched or video.get("pageFetched")),
        "watchUrl": watch_url,
        "embedUrl": embed_url,
        "sourceFeed": source_feed,
        "comments": comments,
        "commentsFetched": bool(comments),
    }
    return make_record(
        "youtube",
        vid,
        video["title"],
        watch_url,
        summary=summary,
        text="\n\n".join(bits),
        author=channel,
        published_at=video.get("publishedAt") or "",
        tags=tags,
        metrics={"views": views},
        meta=meta,
    )


def _channel_videos(channel: str, channel_id: str, result: ConnectorResult) -> list[dict]:
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={http.quote(channel_id)}"
    out = []
    try:
        raw = http.get_text(url, timeout=25, retries=1, accept="application/atom+xml, application/xml, */*")
        root = ET.fromstring(raw)
    except Exception as exc:
        result.errors.append(f"rss {channel}: {str(exc)[:110]}")
        return out
    feed_title = (root.findtext("a:title", default=channel, namespaces=NS) or channel).strip()
    for entry in root.findall("a:entry", NS):
        vid = (entry.findtext("yt:videoId", default="", namespaces=NS) or "").strip()
        title = util.clean_inline(entry.findtext("a:title", default="", namespaces=NS), 280)
        if not vid or not title or not _latin_title(title):
            continue
        group = entry.find("media:group", NS)
        description = ""
        thumb = ""
        views = 0
        if group is not None:
            description = util.clean_plain(group.findtext("media:description", default="", namespaces=NS), max_chars=6000)
            thumb_el = group.find("media:thumbnail", NS)
            if thumb_el is not None:
                thumb = thumb_el.attrib.get("url") or ""
            stats = group.find("media:community/media:statistics", NS)
            if stats is not None:
                try:
                    views = int(stats.attrib.get("views") or 0)
                except ValueError:
                    views = 0
        published = entry.findtext("a:published", default="", namespaces=NS)
        channel_name = entry.findtext("a:author/a:name", default=feed_title, namespaces=NS) or feed_title
        out.append({
            "videoId": vid,
            "title": title,
            "channel": channel_name,
            "channelId": channel_id,
            "description": description,
            "publishedText": "",
            "publishedAt": published,
            "viewsText": f"{views:,} views" if views else "",
            "views": views,
            "length": "",
            "thumbnail": thumb,
            "playable": True,
        })
    return out


def _search_query(query: str) -> list[dict]:
    url = http.with_query("https://www.youtube.com/results", {"search_query": query, "hl": "en", "gl": "US"})
    html = http.get_text(
        url, timeout=35, retries=2, max_bytes=3_200_000, ua=http.BROWSER_UA,
        headers={"Accept-Language": "en-US,en;q=0.9"},
        accept="text/html,application/xhtml+xml,*/*",
    )
    return [_video_record(video, query, source_feed="search") for video in _parse_search_html(html)]


def _channel_videos_result(item: tuple[str, str]) -> tuple[list[dict], list[str]]:
    channel, channel_id = item
    holder = ConnectorResult()
    videos = _channel_videos(channel, channel_id, holder)
    return videos, holder.errors


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult()
    result.endpoints.append("https://www.youtube.com/results")
    queries = QUICK_QUERIES if quick else QUERIES
    search_batches, search_errors = safe_parallel(queries, _search_query, workers=4)
    for batch in search_batches:
        if batch:
            result.records.extend(batch)
    for err in search_errors[:8]:
        result.errors.append(f"search: {str(err)[:110]}")

    rss_videos: list[dict] = []
    result.endpoints.append("https://www.youtube.com/feeds/videos.xml")
    channel_batches, channel_errors = safe_parallel(CHANNELS, _channel_videos_result, workers=4)
    for err in channel_errors[:6]:
        result.errors.append(f"rss: {str(err)[:110]}")
    for batch in channel_batches:
        if not batch:
            continue
        videos, feed_errors = batch
        rss_videos.extend(videos)
        for err in feed_errors[:2]:
            result.errors.append(err[:110])

    # Merge: RSS gives exact dates and full descriptions when a video appears there.
    by_id: dict[str, dict] = {}
    for record in result.records:
        by_id[record["external_id"]] = record
    for video in rss_videos:
        existing = by_id.get(video["videoId"])
        search_query = ""
        views = int(video.get("views") or 0)
        if existing:
            search_query = (existing.get("meta") or {}).get("searchQuery") or ""
            views = max(views, int((existing.get("metrics") or {}).get("views") or 0))
            # Prefer RSS full description and exact date.
            if not video.get("description") and existing.get("summary"):
                video["description"] = existing.get("summary") or ""
        video["views"] = views
        by_id[video["videoId"]] = _video_record(video, search_query, source_feed="channel-rss")

    ordered = sorted(by_id.values(), key=lambda r: int((r.get("metrics") or {}).get("views") or 0), reverse=True)
    if not ordered:
        raise RuntimeError("YouTube returned no videos.")

    # Fetch actual watch pages for the most popular videos: full descriptions,
    # exact dates, keywords, duration, category, and playability.
    watch_cap = 24 if quick else 300
    targets = ordered[:watch_cap]
    comment_ids: set[str] = set()
    if quick:
        comment_ids.update(record["external_id"] for record in targets[:2])
    else:
        comment_ids.update(record["external_id"] for record in targets[:30])
        per_query: dict[str, str] = {}
        for record in ordered:
            query = str((record.get("meta") or {}).get("searchQuery") or "")
            if query and query not in per_query:
                per_query[query] = record["external_id"]
        for query, external_id in list(per_query.items())[:110]:
            comment_ids.add(external_id)
    if targets:
        config = _innertube_config()
        result.endpoints.append("https://www.youtube.com/youtubei/v1/player")
        details_list, _errors = safe_parallel(
            [
                (record["external_id"], record["external_id"] in comment_ids, config)
                for record in targets
            ],
            _fetch_watch,
            workers=5,
        )
        failed = 0
        for record, details in zip(targets, details_list):
            if not details:
                failed += 1
                continue
            old_meta = record.get("meta") or {}
            try:
                old_views = int((record.get("metrics") or {}).get("views") or 0)
            except (TypeError, ValueError):
                old_views = 0
            merged_video = {
                "videoId": record["external_id"],
                "title": details.get("title") or record["title"],
                "channel": details.get("channel") or record.get("author") or old_meta.get("channel") or "",
                "channelId": details.get("channelId") or old_meta.get("channelId") or "",
                "description": details.get("description") or "",
                "views": max(int(details.get("views") or 0), old_views),
                "viewsText": f"{max(int(details.get('views') or 0), old_views):,} views",
                "lengthSeconds": int(details.get("lengthSeconds") or old_meta.get("durationSeconds") or 0),
                "publishedAt": details.get("publishedAt") or record.get("published_at") or "",
                "publishedText": old_meta.get("publishedText") or "",
                "keywords": details.get("keywords") or old_meta.get("keywords") or [],
                "category": details.get("category") or old_meta.get("category") or "",
                "playable": bool(details.get("playable")),
                "pageFetched": True,
                "comments": details.get("comments") or old_meta.get("comments") or [],
                "thumbnail": f"https://i.ytimg.com/vi/{record['external_id']}/hqdefault.jpg",
                "length": _format_duration(int(details.get("lengthSeconds") or 0)) or old_meta.get("length") or "",
            }
            if not merged_video["title"] or not _latin_title(merged_video["title"]):
                continue
            by_id[record["external_id"]] = _video_record(
                merged_video,
                old_meta.get("searchQuery") or "",
                page_fetched=True,
                source_feed=old_meta.get("sourceFeed") or "search",
            )
        if failed:
            result.errors.append(f"{failed} of {len(targets)} watch pages unavailable")

    result.records = sorted(by_id.values(), key=lambda r: int((r.get("metrics") or {}).get("views") or 0), reverse=True)
    return result
