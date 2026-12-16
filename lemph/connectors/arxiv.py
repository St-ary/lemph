"""arXiv connector — recent AI / CS papers via the export API."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult

API = "http://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
CATEGORIES = "cat:cs.AI OR cat:cs.LG OR cat:cs.CL OR cat:cs.SE OR cat:cs.CR OR cat:cs.RO OR cat:cs.DC"


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    max_results = 45 if quick else 220
    params = {
        "search_query": CATEGORIES,
        "start": "0",
        "max_results": str(max_results),
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    try:
        raw = http.get_text(http.with_query(API, params), timeout=60, retries=3)
        root = ET.fromstring(raw)
    except Exception as exc:
        raise RuntimeError(f"arXiv fetch failed: {str(exc)[:160]}") from exc
    for entry in root.findall("a:entry", NS):
        raw_id = (entry.findtext("a:id", default="", namespaces=NS) or "").strip()
        if not raw_id:
            continue
        external_id = raw_id.rstrip("/").rsplit("/", 1)[-1]
        title = util.clean_inline(entry.findtext("a:title", default="", namespaces=NS), 320)
        abstract = util.clean_plain(entry.findtext("a:summary", default="", namespaces=NS), max_chars=12000)
        authors = [util.clean_inline(a.findtext("a:name", default="", namespaces=NS), 120) for a in entry.findall("a:author", NS)]
        authors = [a for a in authors if a]
        published = entry.findtext("a:published", default="", namespaces=NS)
        updated = entry.findtext("a:updated", default="", namespaces=NS)
        categories = [c.attrib.get("term", "") for c in entry.findall("a:category", NS) if c.attrib.get("term")]
        primary_el = entry.find("arxiv:primary_category", NS)
        primary = primary_el.attrib.get("term", "") if primary_el is not None else (categories[0] if categories else "")
        links = {}
        for link in entry.findall("a:link", NS):
            rel = link.attrib.get("rel") or link.attrib.get("title") or "link"
            href = link.attrib.get("href", "")
            if href:
                links[rel] = href
        pdf_url = ""
        for link in entry.findall("a:link", NS):
            if link.attrib.get("title") == "pdf":
                pdf_url = link.attrib.get("href", "")
        journal = entry.findtext("arxiv:journal_ref", default="", namespaces=NS)
        doi = entry.findtext("arxiv:doi", default="", namespaces=NS)
        text = "\n\n".join(x for x in [abstract, ("Authors: " + ", ".join(authors)) if authors else "", journal] if x)
        summary = util.truncate(abstract, 360)
        tags = [primary, *categories[:8], "arxiv", "paper"]
        meta = {
            "arxivId": external_id,
            "primaryCategory": primary,
            "categories": categories[:12],
            "pdfUrl": pdf_url,
            "authors": authors[:20],
            "journalRef": journal,
            "doi": doi,
        }
        record = make_record(
            "arxiv",
            external_id,
            title,
            raw_id.replace("http://", "https://"),
            summary=summary,
            text=text,
            author=", ".join(authors[:3]) + (" et al." if len(authors) > 3 else ""),
            published_at=published,
            updated_at=updated,
            tags=tags,
            meta=meta,
        )
        result.records.append(record)
    return result
