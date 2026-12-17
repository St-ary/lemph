"""SQLite FTS5 search index for Lemph Engine."""

from __future__ import annotations

import html
import json
import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from collections import Counter, defaultdict

from . import util
from .connectors import NSFW_SOURCE_SLUGS, VIDEO_SOURCE_SLUGS
from .normalize import validate_record
from .official import OFFICIAL_SITES, find_official

MARK_OPEN = "\x01"
MARK_CLOSE = "\x02"

# Explicit adult-search terms used only server-side for query gating. Ordinary
# queries stay filtered; adult results are returned only for explicit queries.
NSFW_QUERY_TERMS = frozenset({
    "nsfw", "porn", "pornography", "pornographic", "pornhub", "xvideos", "xnxx",
    "xhamster", "redtube", "eporner", "redgifs", "tnaflix", "xozilla", "porn300",
    "drtuber", "iceporn", "viptube", "pornhat", "bellesa", "frolicme", "lustery",
    "makelovenotporn", "brightdesire", "erikalust", "xxx", "hentai", "rule34", "r34", "onlyfans", "nude", "nudes",
    "nudity", "naked", "erotic", "erotica", "sex", "sexy", "sexual", "adult",
    "milf", "bdsm", "fetish", "lewd", "boobs", "boob", "tits", "titty",
    "pussy", "dick", "cock", "cum", "orgasm", "masturbation", "escort",
    "camgirl", "camsex", "nsfl", "thot", "slut", "gonewild",
})


def is_nsfw_query(q: str) -> bool:
    """True only when the query itself explicitly asks for adult content."""
    text = (q or "").strip().lower()
    if not text:
        return False
    if re.search(r"18\s*\+|18\s*plus", text):
        return True
    return bool(set(re.findall(r"[a-z0-9]+", text)) & NSFW_QUERY_TERMS)

# ── Spell correction + related-search helpers ──────────────────────────────
_SPELL_WORD_RE = re.compile(r"[A-Za-z]+")
_SPELL_CACHE_TTL = 600.0

_REL_STOP = frozenset(
    "a an the of to in on for and or with from by is are was were be been at as it its "
    "this that these those you your we our they their he she his her i me my how what why "
    "when where who which will can do does did not no yes just also more most all any some "
    "very too than then there here about into over after before out up down off only own "
    "same so such".split()
)
_REL_NOISE = frozenset(
    "new com org net amp quot gt lt utm min mins minute minutes sec secs second seconds "
    "hour hours day days week weeks month months year years part episode episodes ep vs ft "
    "feat official trailer trailers update updates news video videos youtube reddit wikipedia "
    "github hackernews web page link q&a article blog post story top reviews tech technology "
    "business finance health education entertainment world politics science culture lifestyle "
    "food cooking sports music movies tv books travel shopping software development programming "
    "open source howto style people blogs film animation content original javascript "
    "typescript npm pypi image images docs documentation tools tool now first system reveals "
    "them promo january february march april may june july august september october november "
    "december jan feb mar apr jun jul aug sep sept oct nov dec mon tue wed thu fri sat sun "
    "hn ask show gear credit cards coupons coupon recipes fitness home solar ocean camping "
    "but because right start one two don want tested point perfect ultimate awards codes "
    "search partial".split()
)
_REL_MODS = frozenset(
    "easy quick simple best top cheap free healthy vegan vegetarian beginner advanced new "
    "latest budget gaming professional online homemade authentic creamy crispy slow instant "
    "student students affordable winter summer spring autumn fall holiday christmas cold warm "
    "hot severe extreme freezing rainy sunny local".split()
)
_REL_RANK_MODS = frozenset("best top cheap free new latest budget".split())
_REL_EXTRA_MOD = frozenset("high low gluten dairy egg air protein".split())
_REL_BAD_INSERT = frozenset(
    "guide guides buying buy buys deal deals price prices review reviews rating ratings list "
    "lists pick picks sale sales comparison specs gear best top new".split()
)
_REL_LAPTOP_ATTRS = frozenset(
    "gaming budget student students business work office school college programming coding "
    "video editing travel lightweight convertible touchscreen chromebook lenovo dell hp asus "
    "acer apple macbook msi razer samsung microsoft framework thinkpad".split()
)
_REL_INSERT_HEADS = frozenset(
    "recipe recipes laptop laptops phone phones meal meals workout workouts dress dresses shoe "
    "shoes shirt shirts car cars hotel hotels flight flights job jobs gift gifts toy toys book "
    "books movie movies game games app apps tool tools project projects cake cakes dessert "
    "desserts dinner dinners breakfast lunch snack snacks drink drinks headphone headphones "
    "camera cameras watch watches desk desks chair chairs bed beds sofa sofas table tables "
    "lamp lamps decor vacation vacations destination destinations trip trips".split()
)
_REL_DROP_HEADS = frozenset(
    "tutorial tutorials guide guides course courses tips ideas review reviews".split()
)
_REL_SUFFIX_TOPICS = frozenset(
    "deal deals guide guides review reviews price prices brand brands sale sales comparison "
    "comparisons".split()
)
_REL_BRAND_WORDS = frozenset(
    "youtube google amazon reddit wikipedia github python openai chatgpt iphone android "
    "windows linux nvidia tesla spacex facebook instagram tiktok netflix spotify gmail maps "
    "pypi arxiv wikimedia openverse openalex anthropic vercel npm apple microsoft samsung bbc "
    "cnn wired guardian economist mashable cnet zdnet theverge arstechnica stackexchange "
    "huggingface hackernews".split()
)
_REL_GENERIC_TAILS = frozenset(
    "news tips guide guides tutorial tutorials review reviews ideas update updates".split()
)


def _rel_words(raw: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9+]+", (raw or "").lower()):
        if len(w) >= 2 or w == "ai":
            out.append(w)
    return out


def _rel_tok_match(word: str, qws: list[str]) -> bool:
    for q in qws:
        if word == q:
            return True
        if len(q) >= 4 and word.startswith(q) and len(word) <= len(q) + 2:
            return True
        if len(word) >= 4 and q.startswith(word) and len(q) <= len(word) + 2:
            return True
    return False


def _rel_clean_token(word: str) -> bool:
    if not re.search(r"[a-z]", word):
        return False
    if any(ch.isdigit() for ch in word):
        return False
    if len(word) > 24:
        return False
    return True


def _rel_clean_tag(raw: object) -> str:
    text = str(raw or "").strip().lower()
    text = text.replace("#", " ").replace("_", " ").replace("-", " ")
    text = re.sub(r"[^a-z0-9+& ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _edit_distance(a: str, b: str, maxd: int) -> int:
    """Optimal-string-alignment (Damerau-Levenshtein) distance, bounded."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if abs(la - lb) > maxd:
        return maxd + 1
    prev2: list[int] | None = None
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [maxd + 1] * (lb + 1)
        cur[0] = i
        row_min = i if i <= maxd else maxd + 1
        lo = max(1, i - maxd)
        hi = min(lb, i + maxd)
        ai = a[i - 1]
        for j in range(lo, hi + 1):
            cost = 0 if ai == b[j - 1] else 1
            val = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and ai == b[j - 2] and a[i - 2] == b[j - 1]:
                val = min(val, prev2[j - 2] + 1)
            cur[j] = val
            if val < row_min:
                row_min = val
        if row_min > maxd:
            return maxd + 1
        prev2, prev = prev, cur
    return prev[lb]

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    homepage TEXT NOT NULL DEFAULT '',
    docs_url TEXT NOT NULL DEFAULT '',
    icon TEXT NOT NULL DEFAULT '',
    accent TEXT NOT NULL DEFAULT '',
    record_count INTEGER NOT NULL DEFAULT 0,
    archive_bytes INTEGER NOT NULL DEFAULT 0,
    crawled_at TEXT NOT NULL DEFAULT '',
    manifest_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS docs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    url TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL DEFAULT '',
    author TEXT NOT NULL DEFAULT '',
    published_at TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    metrics_json TEXT NOT NULL DEFAULT '{}',
    meta_json TEXT NOT NULL DEFAULT '{}',
    crawled_at TEXT NOT NULL DEFAULT '',
    nsfw INTEGER NOT NULL DEFAULT 0,
    UNIQUE(source, external_id)
);

CREATE INDEX IF NOT EXISTS idx_docs_source ON docs(source);
CREATE INDEX IF NOT EXISTS idx_docs_published ON docs(published_at);

CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(
    title,
    summary,
    text,
    tags,
    content='docs',
    content_rowid='id',
    tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS docs_ai AFTER INSERT ON docs BEGIN
    INSERT INTO docs_fts(rowid, title, summary, text, tags)
    VALUES (new.id, new.title, new.summary, new.text, new.tags);
END;

CREATE TRIGGER IF NOT EXISTS docs_ad AFTER DELETE ON docs BEGIN
    INSERT INTO docs_fts(docs_fts, rowid, title, summary, text, tags)
    VALUES ('delete', old.id, old.title, old.summary, old.text, old.tags);
END;

CREATE TRIGGER IF NOT EXISTS docs_au AFTER UPDATE ON docs BEGIN
    INSERT INTO docs_fts(docs_fts, rowid, title, summary, text, tags)
    VALUES ('delete', old.id, old.title, old.summary, old.text, old.tags);
    INSERT INTO docs_fts(rowid, title, summary, text, tags)
    VALUES (new.id, new.title, new.summary, new.text, new.tags);
END;
"""


class SearchError(Exception):
    pass


def _words(raw: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:_[^\W_]+)*", raw, flags=re.UNICODE)


def parse_query(q: str) -> list[tuple[str, bool]]:
    """Parse a user query into [(fragment, is_phrase)] tokens.

    Quoted text becomes a phrase; unquoted words become prefix terms.
    Everything is reduced to alphanumeric tokens so FTS5 operators can never be
    injected by the user.
    """
    tokens: list[tuple[str, bool]] = []
    text = (q or "").strip()
    if not text:
        return tokens
    i = 0
    length = len(text)
    while i < length:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue
        if ch in ('"', "“", "”"):
            closing = '"' if ch != "“" else "”"
            j = i + 1
            while j < length and text[j] != closing and text[j] != '"':
                j += 1
            phrase = text[i + 1 : j]
            words = _words(phrase)
            if words:
                tokens.append(('"' + " ".join(words) + '"', True))
            i = j + 1 if j < length else j
            continue
        j = i
        while j < length and not text[j].isspace() and text[j] not in ('"', "“", "”"):
            j += 1
        raw = text[i:j]
        words = _words(raw)
        if words:
            if len(words) > 1:
                tokens.append(('"' + " ".join(words) + '"', True))
            else:
                word = words[0]
                tokens.append((word + ("*" if len(word) >= 2 else ""), False))
        i = j
    return tokens[:12]


def build_fts_query(q: str, mode: str = "AND") -> str:
    tokens = parse_query(q)
    if not tokens:
        return ""
    joiner = " OR " if mode == "OR" else " AND "
    return joiner.join(fragment for fragment, _ in tokens)


def highlight_html(raw: str) -> str:
    """Escape plain text and convert FTS snippet markers into <mark> tags."""
    if not raw:
        return ""
    escaped = html.escape(raw, quote=False)
    return escaped.replace(MARK_OPEN, "<mark>").replace(MARK_CLOSE, "</mark>")


def plain_preview(text: str, limit: int = 300) -> str:
    if not text:
        return ""
    trimmed = re.sub(r"\s+", " ", text).strip()
    if len(trimmed) > limit:
        trimmed = trimmed[: limit - 1].rstrip() + "…"
    return html.escape(trimmed, quote=False)


# A small authority prior keeps official docs above loose community matches
# when BM25 scores are nearly tied. It is deliberately mild: title matches and
# term frequency still dominate.
_SOURCE_BOOST = {
    "anthropic": 1.8, "openai": 1.8, "cloudflare": 1.6, "vercel": 1.6,
    "mdn": 1.5, "linux": 1.5, "wikipedia": 1.2, "arxiv": 1.0,
    "stackoverflow": 1.0, "github": 0.8, "pypi": 0.7, "npm": 0.6,
    "crates": 0.6, "docker": 0.6, "huggingface": 0.6, "devto": 0.2,
    "hackernews": 0.2, "reddit": 0.1, "youtube": 0.0,
    "gitlab": 0.6, "medium": 0.5, "bbc": 0.4, "theverge": 0.4,
    "arstechnica": 0.4, "itunes": 0.4, "openlibrary": 0.4,
    "npr": 0.35, "techcrunch": 0.3, "wired": 0.35, "aljazeera": 0.25,
    "guardian": 0.4, "spacecom": 0.4, "cbssports": 0.25, "nasa": 0.5,
    "wikivoyage": 0.5, "themealdb": 0.45, "artic": 0.45, "steam": 0.4,
    "stackexchange": 0.8, "tvmaze": 0.4,
    "nytimes": 0.4, "nbcnews": 0.35, "cbsnews": 0.35, "cnet": 0.4,
    "engadget": 0.35, "pcgamer": 0.35, "polygon": 0.35, "pitchfork": 0.35,
    "slickdeals": 0.35, "clevelandart": 0.45, "openfoodfacts": 0.4,
    "f34rless": 0.6, "wikibooks": 1.0, "macrumors": 0.35, "ninetofivemac": 0.35,
    "ninetofivegoogle": 0.35, "androidpolice": 0.3, "androidcentral": 0.3, "skynews": 0.35,
    "theatlantic": 0.45, "bbcsport": 0.3, "gamesradar": 0.35, "nintendolife": 0.35,
    "collider": 0.3, "denofgeek": 0.3, "bonappetit": 0.45, "healthline": 0.5,
    "tasteofhome": 0.45, "nomadicmatt": 0.45, "xda": 0.3, "howtogeek": 0.35,

    "foxnews": 0.35,
    "washingtonpost": 0.35,
    "axios": 0.35,
    "newsweek": 0.35,
    "time": 0.35,
    "bloomberg": 0.35,
    "economist": 0.35,
    "thehill": 0.35,
    "cnbc": 0.35,
    "marketwatch": 0.35,
    "nerdwallet": 0.5,
    "fortune": 0.35,
    "forbes": 0.35,
    "motleyfool": 0.35,
    "businessinsider": 0.35,
    "gizmodo": 0.35,
    "mashable": 0.35,
    "zdnet": 0.35,
    "makeuseof": 0.35,
    "digitaltrends": 0.35,
    "tomshardware": 0.35,
    "androidauthority": 0.35,
    "theregister": 0.35,
    "prevention": 0.45,
    "womenshealth": 0.45,
    "statnews": 0.4,
    "medicalxpress": 0.4,
    "sciencedaily": 0.4,
    "bbcgoodfood": 0.45,
    "delish": 0.4,
    "epicurious": 0.4,
    "budgetbytes": 0.45,
    "skinnytaste": 0.45,
    "loveandlemons": 0.45,
    "spendwithpennies": 0.45,
    "thepioneerwoman": 0.4,
    "wirecutter": 0.55,
    "sportsillustrated": 0.3,
    "skysports": 0.3,
    "yahoosports": 0.3,
    "mlb": 0.3,
    "variety": 0.3,
    "hollywoodreporter": 0.3,
    "rollingstone": 0.3,
    "billboard": 0.3,
    "ign": 0.3,
    "gamespot": 0.3,
    "eurogamer": 0.3,
    "cntraveler": 0.4,
    "thepointsguy": 0.45,
    "skift": 0.4,
    "architecturaldigest": 0.4,
    "countryliving": 0.4,
    "housebeautiful": 0.4,
    "goodhousekeeping": 0.4,
    "familyhandyman": 0.45,

    "openalex": 0.45,
    "wikimedia": 0.45,
    "openverse": 0.4,
    "techradar": 0.35,
    "bleepingcomputer": 0.35,
    "krebs": 0.4,
    "neowin": 0.3,
    "windowscentral": 0.3,
    "phonearena": 0.3,
    "gsmarena": 0.3,
    "rockpapershotgun": 0.3,
    "destructoid": 0.3,
    "nintendoeverything": 0.3,
    "pushsquare": 0.3,
    "indiewire": 0.3,
    "slashfilm": 0.3,
    "cookieandkate": 0.45,
    "pinchofyum": 0.4,
    "elledecor": 0.4,
    "veranda": 0.4,
    "domino": 0.4,

    "independent": 0.35,
    "euronews": 0.32,
    "france24": 0.32,
    "dw": 0.35,
    "abcnews": 0.35,
    "latimes": 0.35,
    "politico": 0.35,
    "thenextweb": 0.32,
    "slashdot": 0.32,
    "newscientist": 0.4,
    "smithsonianmag": 0.4,
    "physorg": 0.35,
    "lithub": 0.45,
    "minimalistbaker": 0.38,
    "halfbakedharvest": 0.38,
    "recipetineats": 0.4,
    "smittenkitchen": 0.4,
    "espn": 0.4,
    "sbnation": 0.3,
    "runnersworld": 0.4,
    "deadline": 0.35,
    "thewrap": 0.32,
    "nme": 0.32,
    "consequence": 0.32,
    "caranddriver": 0.35,
    "jalopnik": 0.3,
    "thedrive": 0.3,
}

_IMAGE_SQL = (
    "(COALESCE(json_extract(d.meta_json, '$.thumbnail'), '') <> '' "
    "OR COALESCE(json_extract(d.meta_json, '$.image'), '') <> '')"
)


def _query_words(q: str) -> list[str]:
    out: list[str] = []
    for fragment, _is_phrase in parse_query(q):
        cleaned = fragment.strip('"').replace("*", "")
        for word in _words(cleaned):
            low = word.lower()
            if low not in out:
                out.append(low)
    return out[:12]


def _stem(term: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(term) > len(suffix) + 2 and term.endswith(suffix):
            return term[: -len(suffix)]
    return term


def _title_tokens(title: str) -> list[str]:
    return [w.lower() for w in _words(title or "")]


def _title_hits(term: str, tokens: list[str]) -> bool:
    stem = _stem(term)
    for token in tokens:
        if token == term or token.startswith(stem) or (len(token) >= 3 and stem.startswith(token)):
            return True
    return False


def rerank_rows(rows: list[sqlite3.Row], q: str) -> list[sqlite3.Row]:
    """Blend BM25 with title coverage, phrase presence, and source authority."""
    terms = _query_words(q)
    if not terms:
        return list(rows)
    phrase = " ".join(terms)
    scored: list[tuple[float, int, sqlite3.Row]] = []
    for idx, row in enumerate(rows):
        base = -float(row["rank"] or 0.0)
        tokens = _title_tokens(row["title"] or "")
        hits = sum(1 for term in terms if _title_hits(term, tokens))
        ratio = hits / len(terms)
        bonus = 5.0 * ratio
        if hits == len(terms):
            bonus += 3.5
        if len(terms) > 1 and phrase in " ".join(tokens):
            bonus += 1.5
        score = base + bonus + _SOURCE_BOOST.get(row["source"], 0.0)
        scored.append((score, idx, row))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [row for _score, _idx, row in scored]


def _snippet_for(row: sqlite3.Row) -> str:
    summary_snip = row["summary_snip"] or ""
    text_snip = row["text_snip"] or ""
    if MARK_OPEN in summary_snip:
        chosen = summary_snip
    elif MARK_OPEN in text_snip:
        chosen = text_snip
    elif row["summary"]:
        chosen = summary_snip or plain_preview(row["summary"], 300)
    else:
        chosen = text_snip or plain_preview(row["text"], 300)
    return highlight_html(chosen)


class SearchIndex:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def connect(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout=15000")
            conn.execute("PRAGMA temp_store=MEMORY")
            if write:
                conn.execute("PRAGMA synchronous=NORMAL")
            yield conn
            if write:
                conn.commit()
        except Exception:
            if write:
                try:
                    conn.rollback()
                except Exception:
                    pass
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self.connect(write=True) as conn:
            try:
                conn.execute("PRAGMA journal_mode=WAL")
            except sqlite3.DatabaseError:
                pass
            conn.executescript(SCHEMA_SQL)
            doc_cols = {r[1] for r in conn.execute("PRAGMA table_info(docs)").fetchall()}
            if "nsfw" not in doc_cols:
                conn.execute("ALTER TABLE docs ADD COLUMN nsfw INTEGER NOT NULL DEFAULT 0")
            row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            if row is None:
                conn.execute("INSERT INTO meta(key, value) VALUES('schema_version', '1')")
            elif row["value"] != "1":
                raise SearchError(f"Unsupported index schema version: {row['value']}")

    # -- meta -----------------------------------------------------------
    def get_meta(self, key: str, default: str | None = None) -> str | None:
        with self.connect() as conn:
            row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            return row["value"] if row else default

    def set_meta(self, key: str, value: str) -> None:
        with self.connect(write=True) as conn:
            conn.execute(
                "INSERT INTO meta(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def set_meta_many(self, values: dict[str, Any]) -> None:
        with self.connect(write=True) as conn:
            for key, value in values.items():
                conn.execute(
                    "INSERT INTO meta(key, value) VALUES(?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, str(value)),
                )

    # -- writes ---------------------------------------------------------
    def update_source(self, manifest: dict, records: list[dict]) -> int:
        """Replace all documents for one source and record its manifest."""
        slug = manifest.get("source") or ""
        if not slug:
            raise SearchError("Manifest is missing its source slug.")
        valid = [r for r in records if validate_record(r) and r.get("source") == slug]
        rows = []
        for record in valid:
            tags = util.norm_tags(record.get("tags"), limit=12)
            fts_tags = " " + " ".join(tags) + " " if tags else ""
            public_tags = [t for t in tags if str(t).lower() not in ("nsfw", "18+")]
            meta = record.get("meta") or {}
            is_nsfw = 1 if (
                bool(meta.get("nsfw"))
                or slug in NSFW_SOURCE_SLUGS
                or slug == "redditnsfw"
                or any(str(t).lower() in ("nsfw", "18+") for t in tags)
            ) else 0
            rows.append((
                slug,
                is_nsfw,
                record["external_id"],
                record.get("url", ""),
                record["title"],
                record.get("summary", ""),
                record.get("text", ""),
                record.get("author", ""),
                record.get("published_at", ""),
                record.get("updated_at", ""),
                fts_tags,
                json.dumps(public_tags, ensure_ascii=False),
                json.dumps(record.get("metrics") or {}, ensure_ascii=False, separators=(",", ":")),
                json.dumps(meta, ensure_ascii=False, separators=(",", ":")),
                record.get("crawled_at", ""),
            ))
        if not rows:
            raise SearchError(f"No valid records to index for {slug}.")
        manifest_json = json.dumps(manifest, ensure_ascii=False, separators=(",", ":"))
        with self.connect(write=True) as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM docs WHERE source=?", (slug,))
            conn.executemany(
                """
                INSERT INTO docs(
                    source, nsfw, external_id, url, title, summary, text, author,
                    published_at, updated_at, tags, tags_json, metrics_json,
                    meta_json, crawled_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.execute(
                """
                INSERT INTO sources(
                    slug, name, category, description, homepage, docs_url, icon,
                    accent, record_count, archive_bytes, crawled_at, manifest_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    name=excluded.name, category=excluded.category,
                    description=excluded.description, homepage=excluded.homepage,
                    docs_url=excluded.docs_url, icon=excluded.icon,
                    accent=excluded.accent, record_count=excluded.record_count,
                    archive_bytes=excluded.archive_bytes,
                    crawled_at=excluded.crawled_at, manifest_json=excluded.manifest_json
                """,
                (
                    slug,
                    manifest.get("name", slug),
                    manifest.get("category", ""),
                    manifest.get("description", ""),
                    manifest.get("homepage", ""),
                    manifest.get("docsUrl", ""),
                    manifest.get("icon", ""),
                    manifest.get("accent", ""),
                    len(rows),
                    int(manifest.get("bytes", 0) or 0),
                    manifest.get("crawled_at", "") or manifest.get("crawledAt", ""),
                    manifest_json,
                ),
            )
            conn.commit()
        return len(rows)

    def reset(self) -> None:
        with self.connect(write=True) as conn:
            conn.execute("DELETE FROM docs")
            conn.execute("DELETE FROM sources")
            conn.execute("DELETE FROM meta WHERE key NOT IN ('schema_version')")
            try:
                conn.execute("INSERT INTO docs_fts(docs_fts) VALUES('optimize')")
            except sqlite3.DatabaseError:
                pass
            conn.commit()

    def optimize(self) -> None:
        with self.connect(write=True) as conn:
            try:
                conn.execute("INSERT INTO docs_fts(docs_fts) VALUES('optimize')")
            except sqlite3.DatabaseError:
                pass

    # -- reads ----------------------------------------------------------
    def total_docs(self) -> int:
        with self.connect() as conn:
            return int(conn.execute("SELECT COUNT(*) AS c FROM docs").fetchone()["c"])

    def source_rows(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM sources ORDER BY rowid ASC").fetchall()
        out = []
        for row in rows:
            try:
                manifest = json.loads(row["manifest_json"])
            except Exception:
                manifest = {}
            out.append({
                "slug": row["slug"],
                "name": row["name"],
                "category": row["category"],
                "description": row["description"],
                "homepage": row["homepage"],
                "docsUrl": row["docs_url"],
                "icon": row["icon"],
                "accent": row["accent"],
                "recordCount": row["record_count"],
                "archiveBytes": row["archive_bytes"],
                "crawledAt": row["crawled_at"],
                "manifest": manifest,
            })
        return out

    def stats(self) -> dict:
        with self.connect() as conn:
            total = int(conn.execute("SELECT COUNT(*) AS c FROM docs").fetchone()["c"])
            sources = int(conn.execute("SELECT COUNT(*) AS c FROM sources").fetchone()["c"])
            archive_bytes = int(conn.execute("SELECT COALESCE(SUM(archive_bytes), 0) AS b FROM sources").fetchone()["b"])
            last_crawled = conn.execute("SELECT MAX(crawled_at) AS t FROM sources").fetchone()["t"] or ""
            fts_rows = int(conn.execute("SELECT COUNT(*) AS c FROM docs_fts").fetchone()["c"])
            pages_with_text = int(conn.execute("SELECT COUNT(*) AS c FROM docs WHERE length(text) >= 200").fetchone()["c"])
            video_placeholders = ",".join("?" for _ in VIDEO_SOURCE_SLUGS)
            video_docs = int(
                conn.execute(
                    f"SELECT COUNT(*) AS c FROM docs WHERE source IN ({video_placeholders})", VIDEO_SOURCE_SLUGS
                ).fetchone()["c"]
            )
            built_at = conn.execute("SELECT value FROM meta WHERE key='index_built_at'").fetchone()
            restored_at = conn.execute("SELECT value FROM meta WHERE key='restored_at'").fetchone()
        db_bytes = 0
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(self.db_path) + suffix)
            if p.exists():
                db_bytes += p.stat().st_size
        return {
            "documents": total,
            "sources": sources,
            "pagesWithText": pages_with_text,
            "videos": video_docs,
            "archiveBytes": archive_bytes,
            "lastCrawledAt": last_crawled,
            "ftsRows": fts_rows,
            "dbBytes": db_bytes,
            "builtAt": built_at["value"] if built_at else "",
            "restoredAt": restored_at["value"] if restored_at else "",
        }

    def _facet_query(
        self,
        conn: sqlite3.Connection,
        fts_query: str,
        source: str | None,
        sources: list[str] | None = None,
        image_only: bool = False,
        include_nsfw: bool = False,
    ) -> tuple[int, list[dict]]:
        base_where = "docs_fts MATCH ?"
        base_params: list[Any] = [fts_query]
        if sources:
            base_where += " AND d.source IN (" + ",".join("?" for _ in sources) + ")"
            base_params.extend(sources)
        if not include_nsfw:
            base_where += " AND d.nsfw = 0"
        if image_only:
            base_where += " AND " + _IMAGE_SQL
        count_where = base_where
        count_params = list(base_params)
        if source:
            count_where += " AND d.source = ?"
            count_params.append(source)
        count_sql = (
            "SELECT COUNT(*) AS c FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid "
            f"WHERE {count_where}"
        )
        total = int(conn.execute(count_sql, count_params).fetchone()["c"])
        facet_rows = conn.execute(
            f"""
            SELECT d.source AS source, COUNT(*) AS c
            FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid
            WHERE {base_where}
            GROUP BY d.source ORDER BY c DESC, d.source ASC
            """,
            base_params,
        ).fetchall()
        facets = [{"source": r["source"], "count": int(r["c"])} for r in facet_rows]
        return total, facets

    @staticmethod
    def _row_to_result(row: sqlite3.Row, *, snippet_html: str, relaxed: bool = False) -> dict:
        try:
            tags = json.loads(row["tags_json"] or "[]")
        except Exception:
            tags = []
        try:
            metrics = json.loads(row["metrics_json"] or "{}")
        except Exception:
            metrics = {}
        video = None
        try:
            meta = json.loads(row["meta_json"] or "{}") if "meta_json" in row.keys() else {}
        except Exception:
            meta = {}
        image_url = str(meta.get("thumbnail") or meta.get("image") or "").strip()
        if row["source"] == "youtube":
            vid = str(meta.get("videoId") or "")
            if re.fullmatch(r"[A-Za-z0-9_-]{6,20}", vid):
                video = {
                    "videoId": vid,
                    "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                    "duration": meta.get("duration") or meta.get("length") or "",
                    "durationSeconds": int(meta.get("durationSeconds") or 0),
                    "playable": bool(meta.get("playable", True)),
                    "pageFetched": bool(meta.get("pageFetched", False)),
                }
                image_url = image_url or video["thumbnail"]
        elif row["source"] in VIDEO_SOURCE_SLUGS and image_url.startswith(("http://", "https://")):
            video = {
                "videoId": "",
                "thumbnail": image_url,
                "duration": meta.get("duration") or "",
                "durationSeconds": int(meta.get("durationSeconds") or 0),
                "playable": False,
                "pageFetched": False,
            }
        if image_url and (image_url.startswith("http://") or image_url.startswith("https://")):
            image = {"url": image_url, "title": row["title"], "sourceUrl": row["url"]}
        else:
            image = None
        result = {
            "id": int(row["id"]),
            "source": row["source"],
            "title": row["title"],
            "url": row["url"],
            "author": row["author"],
            "publishedAt": row["published_at"],
            "updatedAt": row["updated_at"],
            "tags": tags[:6],
            "metrics": metrics,
            "snippetHtml": snippet_html,
            "relaxed": relaxed,
        }
        if video:
            result["video"] = video
        if image:
            result["image"] = image
        return result

    def search(
        self,
        q: str,
        *,
        source: str | None = None,
        sources: list[str] | None = None,
        tab: str = "all",
        sort: str = "relevance",
        page: int = 0,
        limit: int = 10,
        offset: int | None = None,
        image_only: bool = False,
        include_nsfw: bool = False,
    ) -> dict:
        started = time.perf_counter()
        q = (q or "").strip()
        source = (source or "").strip() or None
        if sources is not None:
            sources = list(dict.fromkeys(str(s).strip() for s in sources if str(s).strip())) or None
        tab = (tab or "all").strip().lower() or "all"
        page = max(0, int(page))
        limit = max(1, min(50, int(limit)))
        sort = "recent" if sort == "recent" else "relevance"
        custom_offset = None if offset is None else max(0, int(offset))

        # No query: browse a source's curated order, or return an empty page.
        if not q:
            browsed = self._browse(source, page=page, limit=limit, started=started, include_nsfw=include_nsfw)
            browsed["tab"] = "all"
            browsed["sources"] = []
            return browsed

        fts_query = build_fts_query(q, "AND")
        if not fts_query:
            return {
                "query": q, "source": source, "tab": tab, "sources": sources or [],
                "sort": sort, "page": page, "limit": limit,
                "total": 0, "totalPages": 0, "results": [], "facets": [],
                "tookMs": round((time.perf_counter() - started) * 1000, 2), "relaxed": False,
            }

        tokens = parse_query(q)
        relaxed = False
        offset = custom_offset if custom_offset is not None else page * limit

        select_fields = """
            d.id, d.source, d.title, d.url, d.author, d.published_at, d.updated_at,
            d.tags_json, d.metrics_json, d.meta_json, d.summary, d.text,
            snippet(docs_fts, 2, char(1), char(2), ' … ', 30) AS text_snip,
            snippet(docs_fts, 1, char(1), char(2), ' … ', 24) AS summary_snip,
            bm25(docs_fts, 10.0, 6.0, 1.0, 7.0) AS rank
        """

        def run(fts: str, candidate_limit: int, use_offset: bool) -> tuple[int, list[dict], list[sqlite3.Row]]:
            with self.connect() as conn:
                total, facets = self._facet_query(conn, fts, source, sources, image_only=image_only, include_nsfw=include_nsfw)
                if total == 0:
                    return 0, facets, []
                where = "docs_fts MATCH ?"
                params: list[Any] = [fts]
                if source:
                    where += " AND d.source = ?"
                    params.append(source)
                elif sources:
                    where += " AND d.source IN (" + ",".join("?" for _ in sources) + ")"
                    params.extend(sources)
                if not include_nsfw:
                    where += " AND d.nsfw = 0"
                if image_only:
                    where += " AND " + _IMAGE_SQL
                if sort == "recent":
                    order = (
                        "CASE WHEN d.published_at = '' THEN 1 ELSE 0 END ASC, "
                        "d.published_at DESC, rank ASC"
                    )
                else:
                    order = "rank ASC"
                if use_offset:
                    sql = (
                        f"SELECT {select_fields} FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid "
                        f"WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?"
                    )
                    rows = conn.execute(sql, params + [candidate_limit, offset]).fetchall()
                else:
                    sql = (
                        f"SELECT {select_fields} FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid "
                        f"WHERE {where} ORDER BY {order} LIMIT ?"
                    )
                    rows = conn.execute(sql, params + [candidate_limit]).fetchall()
                return total, facets, rows

        # Relevance uses hybrid reranking over a BM25 candidate pool. Recency
        # keeps pure date order. Very deep relevance pages fall back to direct
        # SQL paging to keep query cost bounded.
        deep_page = sort == "relevance" and offset >= 1200
        candidate_limit = limit if sort == "recent" or deep_page else min(1500, max(offset + limit * 4, 160))
        use_offset = sort == "recent" or deep_page

        total, facets, rows = run(fts_query, candidate_limit, use_offset)
        if total == 0 and len(tokens) > 1:
            or_query = build_fts_query(q, "OR")
            if or_query and or_query != fts_query:
                total, facets, rows = run(or_query, candidate_limit, use_offset)
                if total > 0:
                    relaxed = True

        total_pages = (total + limit - 1) // limit if total else 0
        if custom_offset is None and total and page >= total_pages:
            # Clamp out-of-range pages to the last page and re-run there.
            page = max(0, total_pages - 1)
            offset = page * limit
            deep_page = sort == "relevance" and offset >= 1200
            candidate_limit = limit if sort == "recent" or deep_page else min(1500, max(offset + limit * 4, 160))
            use_offset = sort == "recent" or deep_page
            chosen_fts = build_fts_query(q, "OR" if relaxed else "AND")
            total, facets, rows = run(chosen_fts, candidate_limit, use_offset)

        if sort == "relevance" and not deep_page:
            ordered_rows = rerank_rows(rows, q)
            page_rows = ordered_rows[offset : offset + limit]
        else:
            page_rows = rows[:limit]

        results = [
            self._row_to_result(row, snippet_html=_snippet_for(row), relaxed=relaxed)
            for row in page_rows
        ]

        return {
            "query": q,
            "source": source,
            "tab": tab,
            "sources": sources or [],
            "sort": sort,
            "page": page,
            "limit": limit,
            "total": total,
            "totalPages": total_pages,
            "results": results,
            "facets": facets,
            "tookMs": round((time.perf_counter() - started) * 1000, 2),
            "relaxed": relaxed,
            "browse": False,
        }

    def _browse(self, source: str | None, *, page: int, limit: int, started: float, include_nsfw: bool = False) -> dict:
        base = {
            "query": "", "source": source, "tab": "all", "sources": [], "sort": "curated",
            "page": page, "limit": limit,
            "total": 0, "totalPages": 0, "results": [], "facets": [],
            "tookMs": 0.0, "relaxed": False, "browse": True,
        }
        if not source:
            base["tookMs"] = round((time.perf_counter() - started) * 1000, 2)
            return base
        nsfw_filter = "" if include_nsfw else " AND nsfw=0"
        with self.connect() as conn:
            facets_rows = conn.execute(
                "SELECT source, COUNT(*) AS c FROM docs WHERE 1=1" + nsfw_filter +
                " GROUP BY source ORDER BY c DESC, source ASC"
            ).fetchall()
            facets = [{"source": r["source"], "count": int(r["c"])} for r in facets_rows]
            total = int(conn.execute(
                "SELECT COUNT(*) AS c FROM docs WHERE source=?" + nsfw_filter, (source,)
            ).fetchone()["c"])
            total_pages = (total + limit - 1) // limit if total else 0
            if total_pages and page >= total_pages:
                page = total_pages - 1
            rows = conn.execute(
                """
                SELECT id, source, title, url, author, published_at, updated_at,
                       tags_json, metrics_json, meta_json, summary, text
                FROM docs WHERE source=?""" + nsfw_filter + """ ORDER BY id ASC LIMIT ? OFFSET ?
                """,
                (source, limit, page * limit),
            ).fetchall()
        results = []
        for row in rows:
            raw = row["summary"] or row["text"] or ""
            results.append(self._row_to_result(row, snippet_html=plain_preview(raw, 300)))
        base.update({
            "page": page, "total": total, "totalPages": total_pages, "results": results,
            "facets": facets, "tookMs": round((time.perf_counter() - started) * 1000, 2),
        })
        return base

    def get_doc(self, doc_id: int) -> dict | None:
        try:
            doc_id = int(doc_id)
        except (TypeError, ValueError):
            return None
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM docs WHERE id=?", (doc_id,)).fetchone()
        if not row:
            return None
        try:
            tags = json.loads(row["tags_json"] or "[]")
            metrics = json.loads(row["metrics_json"] or "{}")
            meta = json.loads(row["meta_json"] or "{}")
        except Exception:
            tags, metrics, meta = [], {}, {}
        if isinstance(meta, dict):
            meta.pop("nsfw", None)
        return {
            "id": int(row["id"]),
            "source": row["source"],
            "externalId": row["external_id"],
            "title": row["title"],
            "url": row["url"],
            "summary": row["summary"],
            "text": row["text"],
            "author": row["author"],
            "publishedAt": row["published_at"],
            "updatedAt": row["updated_at"],
            "tags": tags,
            "metrics": metrics,
            "meta": meta,
            "crawledAt": row["crawled_at"],
        }

    def suggest(self, q: str, limit: int = 7, include_nsfw: bool = False) -> list[dict]:
        q = (q or "").strip()
        if not q:
            return []
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        prefix = escaped + "%"
        contains = "%" + escaped + "%"
        nsfw_filter = "" if include_nsfw else " AND nsfw = 0"
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT title, source, MIN(id) AS sample_id
                FROM docs
                WHERE lower(title) LIKE lower(?) ESCAPE '\\'""" + nsfw_filter + """
                GROUP BY lower(title), source
                ORDER BY CASE WHEN lower(title) LIKE lower(?) ESCAPE '\\' THEN 0 ELSE 1 END,
                         length(title) ASC
                LIMIT ?
                """,
                (contains, prefix, max(1, min(12, int(limit)))),
            ).fetchall()
        return [{"title": r["title"], "source": r["source"], "id": int(r["sample_id"])} for r in rows]

    # ───────────────────────── Spell correction ─────────────────────────

    def _spell_vocabulary(self) -> tuple[dict[str, int], dict[str, list[tuple[str, int]]]]:
        now = time.monotonic()
        cached = getattr(self, "_spell_cache", None)
        if cached and now - cached["at"] < _SPELL_CACHE_TTL:
            return cached["vocab"], cached["buckets"]
        vocab: Counter[str] = Counter()

        def add_text(text: str, weight: int) -> None:
            for word in re.findall(r"[^\W\d_]+", (text or "").lower()):
                if len(word) >= 2:
                    vocab[word] += weight

        with self.connect() as conn:
            for row in conn.execute(
                "SELECT d.title, d.tags, s.name AS source_name FROM docs d "
                "LEFT JOIN sources s ON s.slug = d.source WHERE d.nsfw = 0"
            ):
                add_text(row["title"] or "", 1)
                add_text(row["tags"] or "", 1)
                add_text(row["source_name"] or "", 25)
            hidden_sources = tuple(sorted(NSFW_SOURCE_SLUGS | {"redditnsfw"}))
            placeholders = ",".join("?" for _ in hidden_sources)
            for row in conn.execute(
                f"SELECT name, category FROM sources WHERE slug NOT IN ({placeholders})", hidden_sources
            ):
                add_text((row["name"] or "") + " " + (row["category"] or ""), 25)
        for entry in OFFICIAL_SITES:
            if entry.get("source") in NSFW_SOURCE_SLUGS:
                continue
            add_text(entry.get("key", ""), 80)
            add_text(entry.get("title", ""), 80)
            for alias in entry.get("aliases", []):
                add_text(str(alias), 80)
            for title, _url in entry.get("sitelinks", []):
                add_text(str(title), 60)
        buckets: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for term, freq in vocab.items():
            if len(term) >= 3:
                buckets[term[0]].append((term, int(freq)))
        self._spell_cache = {"at": now, "vocab": vocab, "buckets": buckets, "corrections": {}}
        return vocab, buckets

    def spell_correct(self, q: str) -> str | None:
        """Return a corrected query when a word looks misspelled, else None."""
        q = (q or "").strip()
        if not q:
            return None
        vocab, buckets = self._spell_vocabulary()
        cache: dict[str, str | None] = self._spell_cache.setdefault("corrections", {})
        key = q.lower()
        if key in cache:
            return cache[key]
        out: list[str] = []
        last = 0
        changed = False
        for match in _SPELL_WORD_RE.finditer(q):
            token = match.group(0)
            out.append(q[last:match.start()])
            last = match.end()
            low = token.lower()
            replacement = token
            if len(low) >= 3 and low not in vocab:
                maxd = 1 if len(low) <= 6 else 2
                best: tuple[tuple[int, int, int, str], str] | None = None
                for term, freq in buckets.get(low[0], ()):
                    diff = len(term) - len(low)
                    if abs(diff) > maxd or freq < 3:
                        continue
                    dist = _edit_distance(low, term, maxd)
                    if dist > maxd:
                        continue
                    score = (dist, -freq, abs(diff), term)
                    if best is None or score < best[0]:
                        best = (score, term)
                if best is not None:
                    cand = best[1]
                    if token.isupper():
                        replacement = cand.upper()
                    elif token[0].isupper():
                        replacement = cand.capitalize()
                    else:
                        replacement = cand
                    if replacement.lower() != low:
                        changed = True
            out.append(replacement)
        out.append(q[last:])
        result = "".join(out).strip() if changed else None
        if len(cache) > 512:
            cache.clear()
        cache[key] = result
        return result

    # ───────────────────────── Related searches ─────────────────────────

    def related_searches(
        self,
        q: str,
        *,
        include_nsfw: bool = False,
        official_entry: dict[str, Any] | None = None,
        limit: int = 8,
    ) -> list[str]:
        base = (q or "").strip()
        official = official_entry or find_official(base)
        if official:
            canonical = str(official.get("key") or "").strip()
            if canonical and canonical.lower() != base.lower():
                # Abbreviations/aliases such as "yt", "gh" or "you tube" use the
                # official site's canonical query for related-search generation.
                base = canonical
                official = find_official(canonical) or official
        qws = [w for w in _rel_words(base) if w not in _REL_STOP]
        if not qws or limit <= 0:
            return []
        cache_key = (base.lower(), bool(include_nsfw), (official_entry or {}).get("key", ""))
        rel_cache = getattr(self, "_related_cache", None)
        if rel_cache is None:
            rel_cache = self._related_cache = {}
        cached = rel_cache.get(cache_key)
        if cached and time.monotonic() - cached[0] < _SPELL_CACHE_TTL:
            return list(cached[1])

        qset = set(qws)
        cands: dict[str, dict[str, Any]] = {}

        def add(candidate: str, score: float, *, allow_noise: bool = False) -> None:
            text = re.sub(r"\s+", " ", candidate or "").strip(" .,&|/-")
            if not text or len(text) > 70:
                return
            low = text.lower()
            ws = _rel_words(low)
            if not ws or low == base.lower() or len(ws) > 4:
                return
            if len(ws) <= len(qws) and all(_rel_tok_match(w, qws) for w in ws):
                return
            if len(set(ws)) < len(ws):
                return
            if "&" in low or "|" in low or "/" in low:
                return
            if ws[0] in _REL_STOP or ws[-1] in _REL_STOP:
                return
            if any(w in _REL_STOP and w not in {"for", "with", "and", "to", "in", "of", "on"} for w in ws[1:-1]):
                return
            if not all(w in _REL_STOP or _rel_clean_token(w) for w in ws):
                return
            if not allow_noise:
                if any(w in _REL_NOISE and not _rel_tok_match(w, qws) for w in ws):
                    return
            if low in cands:
                if score > cands[low]["score"]:
                    cands[low]["score"] = score
                return
            cands[low] = {"text": text, "score": score}

        def add_official(candidate: str, score: float) -> None:
            text = re.sub(r"\s+", " ", candidate or "").strip(" .,&|/-")
            low = text.lower()
            if not text or low == base.lower() or len(_rel_words(low)) > 5:
                return
            if low not in cands:
                cands[low] = {"text": text, "score": score}

        if official:
            for title, _url in official.get("sitelinks", []):
                title_text = str(title).strip()
                tw = _rel_words(title_text)
                if not tw:
                    continue
                if any(_rel_tok_match(w, qws) or w in qset for w in tw):
                    add_official(title_text, 130)
                else:
                    add_official(qws[0] + " " + title_text.lower(), 120)

        fts_query = build_fts_query(base, "AND")
        rows: list[sqlite3.Row] = []
        nsfw_filter = "" if include_nsfw else " AND d.nsfw = 0"
        with self.connect() as conn:
            if fts_query:
                rows = conn.execute(
                    "SELECT d.title, d.tags_json, d.author, d.source, s.name AS source_name "
                    "FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid "
                    "LEFT JOIN sources s ON s.slug = d.source "
                    f"WHERE docs_fts MATCH ?{nsfw_filter} "
                    "ORDER BY bm25(docs_fts, 10.0, 6.0, 1.0, 7.0) LIMIT 80",
                    (fts_query,),
                ).fetchall()
            if not rows and len(qws) > 1:
                or_query = build_fts_query(base, "OR")
                if or_query and or_query != fts_query:
                    rows = conn.execute(
                        "SELECT d.title, d.tags_json, d.author, d.source, s.name AS source_name "
                        "FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid "
                        "LEFT JOIN sources s ON s.slug = d.source "
                        f"WHERE docs_fts MATCH ?{nsfw_filter} "
                        "ORDER BY bm25(docs_fts, 10.0, 6.0, 1.0, 7.0) LIMIT 80",
                        (or_query,),
                    ).fetchall()

        tagw: Counter[str] = Counter()
        tagc: Counter[str] = Counter()
        tagsrc: dict[str, set[str]] = defaultdict(set)
        title_uni: Counter[str] = Counter()
        uni_c: Counter[str] = Counter()
        title_bi: Counter[str] = Counter()
        bi_c: Counter[str] = Counter()
        title_phr: Counter[str] = Counter()
        phr_c: Counter[str] = Counter()
        author_words: set[str] = set()
        source_words: set[str] = set()
        for idx, row in enumerate(rows):
            weight = 1.0 / (1.0 + idx / 20.0)
            author_words.update(_rel_words(_rel_clean_tag(row["author"] or "")))
            source_words.update(_rel_words(_rel_clean_tag(row["source_name"] or "")))
            source_words.add(str(row["source"] or "").lower())
            words = _rel_words(row["title"] or "")
            for n in (2, 3, 4):
                for i in range(len(words) - n + 1):
                    gram = words[i : i + n]
                    if gram[0] in _REL_STOP or gram[-1] in _REL_STOP:
                        continue
                    if sum(1 for g in gram if g in _REL_STOP) > 1:
                        continue
                    if not all(g in _REL_STOP or _rel_clean_token(g) for g in gram):
                        continue
                    if not all(any(_rel_tok_match(g, [qe]) for g in gram) for qe in qws):
                        continue
                    if any(g in _REL_NOISE and not _rel_tok_match(g, qws) for g in gram):
                        continue
                    phrase = " ".join(gram)
                    title_phr[phrase] += weight
                    phr_c[phrase] += 1
            for word in words:
                if (
                    word not in _REL_STOP
                    and not _rel_tok_match(word, qws)
                    and _rel_clean_token(word)
                    and word not in _REL_NOISE
                ):
                    title_uni[word] += weight
                    uni_c[word] += 1
            for a, b in zip(words, words[1:]):
                if a in _REL_STOP or b in _REL_STOP:
                    continue
                if not (_rel_clean_token(a) and _rel_clean_token(b)):
                    continue
                if a in _REL_NOISE or b in _REL_NOISE:
                    continue
                if _rel_tok_match(a, qws) or _rel_tok_match(b, qws):
                    continue
                phrase = a + " " + b
                title_bi[phrase] += weight
                bi_c[phrase] += 1
            try:
                tags = json.loads(row["tags_json"] or "[]")
            except Exception:
                tags = []
            if not isinstance(tags, list):
                tags = []
            for raw in tags:
                tg = _rel_clean_tag(raw)
                if not tg or len(tg) > 36:
                    continue
                tw = _rel_words(tg)
                if not tw or len(tw) > 3:
                    continue
                if any(w in _REL_STOP or not _rel_clean_token(w) for w in tw):
                    continue
                if any(w in _REL_NOISE and not _rel_tok_match(w, qws) for w in tw):
                    continue
                if len(tw) == 1 and (tw[0] in source_words or len(tw[0]) < 3):
                    continue
                if author_words and all(w in author_words for w in tw):
                    continue
                if all(_rel_tok_match(w, qws) for w in tw) and len(tw) == 1:
                    continue
                if len(tw) == 1 and tw[0] in _REL_BRAND_WORDS and not _rel_tok_match(tw[0], qws):
                    continue
                if any(w in source_words for w in tw) and len(tw) == 1:
                    continue
                tagw[tg] += weight
                tagc[tg] += 1
                tagsrc[tg].add(str(row["source"] or ""))

        nrows = max(1, len(rows))
        tag_min = max(2, int(nrows * 0.025 + 0.999))
        uni_min = max(2, int(nrows * 0.03 + 0.999))
        bi_min = max(2, int(nrows * 0.03 + 0.999))
        phrase_min = max(3, int(nrows * 0.08 + 0.999))

        def tag_has_query(phrase: str) -> bool:
            return any(_rel_tok_match(w, qws) for w in _rel_words(phrase))

        def tag_topic_ok(phrase: str) -> bool:
            return tagc[phrase] >= tag_min and len(tagsrc[phrase]) >= 2

        # Direct phrases already present in titles/tags (high-confidence).
        for phrase, score in tagw.most_common(80):
            tw = _rel_words(phrase)
            if (
                len(tw) >= 2
                and tag_has_query(phrase)
                and (tag_topic_ok(phrase) or score >= 0.65)
            ):
                add(phrase, 48 + min(score * 1.8, 14), allow_noise=True)
        for phrase, score in title_phr.most_common(60):
            if phr_c[phrase] >= phrase_min:
                add(phrase, 45 + min(score * 2.2, 14), allow_noise=True)

        topics: Counter[str] = Counter()
        for phrase, score in tagw.items():
            if tag_topic_ok(phrase) and not tag_has_query(phrase):
                topics[phrase] += score * 2.2
        for phrase, score in title_bi.items():
            if bi_c[phrase] >= bi_min:
                topics[phrase] += score
        for phrase, score in title_uni.items():
            if uni_c[phrase] >= uni_min or (
                uni_c[phrase] >= 2 and phrase in _REL_LAPTOP_ATTRS
            ):
                topics[phrase] += score * 0.7

        qlast = qws[-1]
        prefix = " ".join(qws[:-1])
        head_kind = "insert" if qlast in _REL_INSERT_HEADS else ("drop" if qlast in _REL_DROP_HEADS else None)
        leading_rank = qws[0] in _REL_RANK_MODS

        for phrase, score in sorted(topics.items(), key=lambda kv: -kv[1])[:50]:
            pw = _rel_words(phrase)
            if not pw:
                continue
            if any(_rel_tok_match(w, qws) for w in pw):
                continue
            if any(w in source_words for w in pw) and len(pw) == 1:
                continue
            if all(w in _REL_BRAND_WORDS for w in pw):
                continue
            tscore = min(score, 18)
            if len(pw) == 1:
                w = pw[0]
                if w in _REL_MODS:
                    if official:
                        continue
                    if head_kind == "insert" and leading_rank and w not in _REL_RANK_MODS:
                        if qlast in ("laptop", "laptops"):
                            w = {"games": "gaming", "students": "student"}.get(w, w)
                            if w not in _REL_LAPTOP_ATTRS:
                                continue
                        if w == qws[0]:
                            continue
                        add(qws[0] + " " + w + " " + " ".join(qws[1:]), 48 + tscore)
                    else:
                        add(w + " " + base, 48 + tscore)
                elif head_kind == "insert":
                    if len(w) < 3:
                        continue
                    if w in _REL_BAD_INSERT:
                        if leading_rank and w in _REL_SUFFIX_TOPICS:
                            add(base + " " + w, 42 + tscore)
                        continue
                    if qlast in ("laptop", "laptops"):
                        w = {"games": "gaming", "students": "student"}.get(w, w)
                        if w not in _REL_LAPTOP_ATTRS:
                            continue
                    if w == "meals" and qlast in ("recipe", "recipes"):
                        continue
                    if qlast == w or (w.endswith("s") and w[:-1] == qlast):
                        continue
                    if len(qws) == 1:
                        add(w + " " + qlast, 42 + tscore)
                    elif leading_rank:
                        add(qws[0] + " " + w + " " + " ".join(qws[1:]), 44 + tscore)
                    else:
                        add(prefix + " " + w + " " + qlast, 44 + tscore)
                else:
                    if len(w) < 3:
                        continue
                    if qlast in _REL_GENERIC_TAILS and len(qws) > 1:
                        add(prefix + " " + w, 40 + tscore)
                    else:
                        add(base + " " + w, 38 + tscore)
            else:
                if any(w in _REL_BRAND_WORDS for w in pw):
                    continue
                has_head = any(_rel_tok_match(w, [qlast]) for w in pw)
                if head_kind == "insert":
                    if leading_rank:
                        if has_head:
                            add(qws[0] + " " + phrase, 45 + tscore)
                        elif any(w in _REL_BAD_INSERT for w in pw):
                            if pw[-1] in _REL_SUFFIX_TOPICS and not any(w in _REL_NOISE for w in pw):
                                add(base + " " + phrase, 38 + tscore)
                        elif pw[0] in _REL_EXTRA_MOD or pw[-1] in ("free", "friendly"):
                            add(phrase + " " + base, 44 + tscore)
                        elif not any(w in _REL_NOISE for w in pw):
                            add(base + " " + phrase, 41 + tscore)
                    elif has_head:
                        add(phrase, 43 + tscore)
                    elif len(qws) == 1:
                        add(phrase + " " + base, 43 + tscore)
                        add(base + " " + phrase, 38 + tscore)
                    elif pw[0] in _REL_EXTRA_MOD or pw[-1] in ("free", "friendly"):
                        add(phrase + " " + base, 44 + tscore)
                        add(prefix + " " + phrase + " " + qlast, 40 + tscore)
                    else:
                        add(prefix + " " + phrase + " " + qlast, 42 + tscore)
                        add(base + " " + phrase, 36 + tscore)
                elif head_kind == "drop" and prefix:
                    add(prefix + " " + phrase, 46 + tscore)
                    add(base + " " + phrase, 32 + tscore)
                else:
                    if qlast in _REL_GENERIC_TAILS and len(qws) > 1:
                        add(prefix + " " + phrase, 42 + tscore)
                    else:
                        add(base + " " + phrase, 40 + tscore)
                if pw[0] in _REL_MODS and pw[-1] in ("free", "friendly"):
                    add(phrase + " " + base, 43 + tscore)

        def validate(candidate: str) -> int:
            fq = build_fts_query(candidate, "AND")
            if not fq:
                return 0
            with self.connect() as conn:
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM docs_fts CROSS JOIN docs d ON d.id = docs_fts.rowid "
                    f"WHERE docs_fts MATCH ?{nsfw_filter}",
                    (fq,),
                ).fetchone()
            return int(row["c"] or 0)

        out: list[str] = []
        selected: list[str] = []
        items = sorted(cands.items(), key=lambda kv: -kv[1]["score"])
        for _key, value in items:
            text = value["text"]
            tw = _rel_words(text.lower())
            if any(
                len(tw) < len(_rel_words(other.lower()))
                and (
                    " ".join(_rel_words(other.lower())).startswith(" ".join(tw))
                    or " ".join(_rel_words(other.lower())).endswith(" ".join(tw))
                )
                for other in selected
            ):
                continue
            if validate(text) > 0:
                out.append(text)
                selected.append(text)
            if len(out) >= limit:
                break
        if len(rel_cache) > 256:
            rel_cache.clear()
        rel_cache[cache_key] = (time.monotonic(), tuple(out))
        return out
