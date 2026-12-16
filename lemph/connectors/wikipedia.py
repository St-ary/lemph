"""Wikipedia connector — full plain-text extracts for a broad seed set.

MediaWiki only allows one full article extract per request (exlimit=1 for whole
articles), so we search for titles first and then fetch extracts individually in
a small parallel pool.
"""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://en.wikipedia.org/w/api.php"

SEEDS: list[tuple[str, str]] = [
    ("Python (programming language)", "programming"),
    ("JavaScript", "programming"),
    ("TypeScript", "programming"),
    ("Rust (programming language)", "programming"),
    ("Go (programming language)", "programming"),
    ("C++", "programming"),
    ("Java (programming language)", "programming"),
    ("Git", "programming"),
    ("GitHub", "programming"),
    ("Docker (software)", "infrastructure"),
    ("Kubernetes", "infrastructure"),
    ("Linux kernel", "linux"),
    ("Linux", "linux"),
    ("Arch Linux", "linux"),
    ("Ubuntu", "linux"),
    ("Debian", "linux"),
    ("Unix", "linux"),
    ("Operating system", "linux"),
    ("HTTP", "web"),
    ("HTTPS", "web"),
    ("Domain Name System", "networking"),
    ("Cloudflare", "companies"),
    ("Vercel", "companies"),
    ("Next.js", "web"),
    ("React (software)", "web"),
    ("Node.js", "web"),
    ("PostgreSQL", "data"),
    ("SQLite", "data"),
    ("Redis", "data"),
    ("Representational state transfer", "web"),
    ("API", "web"),
    ("JSON", "web"),
    ("WebAssembly", "web"),
    ("Machine learning", "ai"),
    ("Deep learning", "ai"),
    ("Artificial intelligence", "ai"),
    ("Large language model", "ai"),
    ("Generative pre-trained transformer", "ai"),
    ("Claude (language model)", "ai"),
    ("OpenAI", "ai"),
    ("Anthropic", "ai"),
    ("Retrieval-augmented generation", "ai"),
    ("Computer security", "security"),
    ("Cryptography", "security"),
    ("Open-source software", "internet"),
    ("World Wide Web", "internet"),
    ("Search engine", "internet"),
    ("Web crawler", "internet"),
    ("Information retrieval", "internet"),
    ("Cloud computing", "infrastructure"),
    ("Serverless computing", "infrastructure"),
    ("Content delivery network", "networking"),
    ("Microservices", "infrastructure"),
    ("Python Package Index", "programming"),
    ("npm", "programming"),
    ("Hugging Face", "ai"),
    ("YouTube", "internet"),
    ("Reddit", "internet"),
    ("Stack Overflow", "internet"),
    ("Hacker News", "internet"),
    ("arXiv", "science"),
    ("Transformer (deep learning architecture)", "ai"),
    ("Reinforcement learning", "ai"),
    ("Computer network", "networking"),
    ("Virtual machine", "infrastructure"),
    ("Information theory", "science"),
    ("Quantum computing", "science"),
    ("Amazon (company)", "companies"),
    ("Walmart", "companies"),
    ("Apple Inc.", "companies"),
    ("Google", "companies"),
    ("Microsoft", "companies"),
    ("Meta Platforms", "companies"),
    ("Instagram", "internet"),
    ("TikTok", "internet"),
    ("Netflix", "internet"),
    ("Spotify", "internet"),
    ("eBay", "companies"),
    ("Target Corporation", "companies"),
    ("Best Buy", "companies"),
    ("Samsung Electronics", "companies"),
    ("Nvidia", "companies"),
    ("Tesla, Inc.", "companies"),
    ("SpaceX", "science"),
    ("NASA", "science"),
    ("Climate change", "science"),
    ("Association football", "culture"),
    ("Music", "culture"),
    ("Film", "culture"),
    ("Cooking", "culture"),
    ("Health", "science"),
]


def _search(seed: str, count: int) -> list[str]:
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "list": "search", "srsearch": seed, "srlimit": str(count), "srnamespace": "0",
    }
    data = http.get_json(http.with_query(API, params), timeout=30, retries=2)
    return [item.get("title") or "" for item in (data.get("query") or {}).get("search") or [] if item.get("title")]


def _fetch_article(item: tuple[str, str]) -> dict | None:
    title, tag = item
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "titles": title, "redirects": "1",
        "prop": "extracts|info|pageimages", "inprop": "url",
        "explaintext": "1", "exlimit": "1",
        "piprop": "thumbnail", "pithumbsize": "480",
    }
    data = http.get_json(http.with_query(API, params), timeout=35, retries=2)
    pages = (data.get("query") or {}).get("pages") or []
    if not pages:
        return None
    page = pages[0]
    extract = util.clean_plain(page.get("extract") or "", max_chars=28000, unescape=False)
    if len(extract) < 120:
        return None
    actual_title = page.get("title") or title
    url = page.get("fullurl") or ("https://en.wikipedia.org/wiki/" + http.quote(actual_title.replace(" ", "_")))
    summary = util.first_meaningful_paragraph(extract, 340) or util.truncate(extract, 340)
    thumbnail = (page.get("thumbnail") or {}).get("source") or ""
    meta = {
        "pageId": page.get("pageid"),
        "wordCount": len(extract.split()),
        "thumbnail": thumbnail,
        "section": tag,
        "source": "wikipedia",
    }
    return make_record(
        "wikipedia",
        page.get("pageid") or actual_title,
        actual_title,
        url,
        summary=summary,
        text=extract,
        author="Wikipedia",
        tags=[tag, "wikipedia", "encyclopedia"],
        metrics={"words": len(extract.split())},
        meta=meta,
    )


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    seeds = SEEDS[:16] if quick else SEEDS
    per_seed = 2 if quick else 4
    titles: dict[str, str] = {}
    for seed, tag in seeds:
        try:
            added = 0
            for title in _search(seed, per_seed + 1):
                titles.setdefault(title, tag)
                added += 1
                if added >= per_seed:
                    break
        except Exception as exc:
            result.errors.append(f"search {seed}: {str(exc)[:100]}")
    items = list(titles.items())
    records, errors = safe_parallel(_fetch_article, items, workers=6)
    for err in errors[:8]:
        result.errors.append(f"article: {err[:110]}")
    for record in records:
        if record:
            result.records.append(record)
    return result
