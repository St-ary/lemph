"""Stack Exchange connector — top questions and answers across sister sites."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://api.stackexchange.com/2.3"
SITES = [
    ("superuser", "Super User"),
    ("askubuntu", "Ask Ubuntu"),
    ("serverfault", "Server Fault"),
    ("unix", "Unix & Linux"),
    ("security", "Information Security"),
    ("webapps", "Web Applications"),
    ("cooking", "Cooking"),
    ("diy", "Home Improvement"),
    ("gardening", "Gardening & Landscaping"),
    ("travel", "Travel"),
    ("money", "Personal Finance & Money"),
    ("parenting", "Parenting"),
    ("fitness", "Physical Fitness"),
    ("mechanics", "Motor Vehicle Maintenance & Repair"),
    ("outdoors", "The Great Outdoors"),
    ("pets", "Pets"),
    ("lifehacks", "Lifehacks"),
    ("coffee", "Coffee"),
]
QUICK_SITES = SITES[:2]


def _fetch_site(spec: tuple[tuple[str, str], int]) -> tuple[list[dict], list[str]]:
    (slug, name), page_size = spec
    errors: list[str] = []
    params = {
        "order": "desc", "sort": "votes", "site": slug,
        "pagesize": str(page_size), "filter": "withbody",
    }
    data = http.get_json(
        http.with_query(f"{API}/questions", params),
        timeout=30,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    questions = data.get("items") if isinstance(data, dict) else []
    answers_by_question: dict[str, dict] = {}
    question_ids = [str(q.get("question_id")) for q in (questions or []) if isinstance(q, dict) and q.get("question_id")]
    if question_ids:
        try:
            answer_data = http.get_json(
                http.with_query(
                    f"{API}/questions/{';'.join(question_ids)}/answers",
                    {"order": "desc", "sort": "votes", "site": slug, "pagesize": "100", "filter": "withbody"},
                ),
                timeout=30,
                retries=1,
                ua=http.USER_AGENT,
                accept="application/json",
            )
            for answer in (answer_data.get("items") or []) if isinstance(answer_data, dict) else []:
                if not isinstance(answer, dict):
                    continue
                qid = str(answer.get("question_id") or "")
                if qid and qid not in answers_by_question:
                    answers_by_question[qid] = answer
        except Exception as exc:
            errors.append(f"answers {slug}: {str(exc)[:100]}")
    records: list[dict] = []
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        qid = str(q.get("question_id") or "")
        title = util.clean_plain(q.get("title") or "", max_chars=260, unescape=True)
        link = str(q.get("link") or "").strip()
        if not qid or not title or not link.startswith(("http://", "https://")):
            continue
        body = util.strip_html(q.get("body") or "", max_chars=10000)
        if len(body) < 40:
            continue
        answer = answers_by_question.get(qid)
        answer_text = util.strip_html(answer.get("body") or "", max_chars=9000) if answer else ""
        summary = util.first_meaningful_paragraph(body, 340) or f"Question on {name}: {title}"
        text_bits = [f"Question:\n{body}"]
        if answer_text:
            score = answer.get("score")
            text_bits.append(
                f"Top answer (score {score}):\n{answer_text}" if score is not None else f"Top answer:\n{answer_text}"
            )
        owner = q.get("owner") if isinstance(q.get("owner"), dict) else {}
        author = util.clean_inline(owner.get("display_name") or "", 80)
        tags = [str(t) for t in (q.get("tags") or []) if str(t).strip()][:8]
        meta = {
            "site": slug,
            "siteName": name,
            "questionId": q.get("question_id"),
            "link": link,
            "tags": tags,
            "isAnswered": bool(q.get("is_answered")),
            "hasAccepted": bool(answer and answer.get("is_accepted")),
        }
        metrics = {
            "score": int(q.get("score") or 0),
            "answers": int(q.get("answer_count") or 0),
            "views": int(q.get("view_count") or 0),
        }
        records.append(
            make_record(
                "stackexchange",
                f"{slug}:{qid}",
                title,
                link,
                summary=summary,
                text="\n\n".join(text_bits),
                author=author,
                published_at=util.iso_from_epoch(q.get("creation_date")),
                tags=[*tags, slug, "stackexchange", "q&a"],
                metrics=metrics,
                meta=meta,
            )
        )
    return records, errors


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[f"{API}/questions"])
    sites = QUICK_SITES if quick else SITES
    page_size = 8 if quick else 25
    if limit is not None:
        page_size = min(page_size, max(1, int(limit)))
    batches, errors = safe_parallel([(site, page_size) for site in sites], _fetch_site, workers=3)
    for err in errors[:6]:
        result.errors.append(f"site: {err[:110]}")
    seen: set[str] = set()
    records: list[dict] = []
    for batch, site_errors in batches:
        result.errors.extend(site_errors[:4])
        for record in batch or []:
            if record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            records.append(record)
    records.sort(key=lambda r: int((r.get("metrics") or {}).get("score") or 0), reverse=True)
    if limit is not None:
        records = records[: max(0, int(limit))]
    result.records = records
    if not result.records:
        raise RuntimeError("Stack Exchange returned no questions.")
    return result
