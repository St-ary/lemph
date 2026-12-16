"""Stack Overflow connector — high-voted questions via the Stack Exchange API."""

from __future__ import annotations

import time

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult

API = "https://api.stackexchange.com/2.3/questions"
TAGS = ["python", "javascript", "typescript", "reactjs", "node.js", "java", "c++", "go", "rust", "sql", "linux", "docker", "kubernetes", "git"]


def _tag_alias(tag: str) -> list[str]:
    mapping = {"c++": ["c++", "cpp"], "c#": ["c#", "csharp"]}
    return mapping.get(tag, [tag])


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    tags = ["python", "javascript", "typescript", "go"] if quick else TAGS
    pagesize = 20 if quick else 50
    for tag in tags:
        params = {
            "site": "stackoverflow",
            "sort": "votes",
            "order": "desc",
            "pagesize": str(pagesize),
            "tagged": tag,
            "filter": "withbody",
        }
        try:
            data = http.get_json(http.with_query(API, params), timeout=40, retries=2)
        except Exception as exc:
            result.errors.append(f"{tag}: {str(exc)[:120]}")
            continue
        if data.get("backoff"):
            time.sleep(min(10, float(data["backoff"])))
        for item in data.get("items") or []:
            body = util.strip_html(item.get("body") or "", max_chars=18000)
            title = util.clean_plain(item.get("title") or "", unescape=True)
            if not title:
                continue
            q_tags = [str(t) for t in (item.get("tags") or [])]
            display_tags: list[str] = []
            for t in q_tags:
                display_tags.extend(_tag_alias(t))
            owner = item.get("owner") or {}
            creation = util.iso_from_epoch(item.get("creation_date"))
            activity = util.iso_from_epoch(item.get("last_activity_date"))
            summary = util.first_meaningful_paragraph(body, 320) or "Programming question on Stack Overflow."
            text_bits = [body]
            if q_tags:
                text_bits.append("Tags: " + ", ".join(q_tags))
            meta = {
                "questionId": item.get("question_id"),
                "isAnswered": bool(item.get("is_answered")),
                "acceptedAnswerId": item.get("accepted_answer_id"),
                "viewCount": item.get("view_count"),
                "answerCount": item.get("answer_count"),
                "owner": {
                    "name": owner.get("display_name") or "",
                    "reputation": owner.get("reputation"),
                },
                "tags": q_tags,
            }
            record = make_record(
                "stackoverflow",
                item.get("question_id"),
                title,
                item.get("link") or "",
                summary=summary,
                text="\n\n".join(text_bits),
                author=owner.get("display_name") or "",
                published_at=creation,
                updated_at=activity,
                tags=[*display_tags, tag, "stackoverflow"],
                metrics={
                    "score": int(item.get("score") or 0),
                    "views": int(item.get("view_count") or 0),
                    "answers": int(item.get("answer_count") or 0),
                },
                meta=meta,
            )
            result.records.append(record)
        if data.get("quota_remaining") is not None and int(data["quota_remaining"]) < 5:
            result.errors.append("Stack Exchange API quota running low; stopping early.")
            break
        time.sleep(0.15)
    return result
