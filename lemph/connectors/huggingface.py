"""Hugging Face connector — popular models and their model cards."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

LIST_API = "https://huggingface.co/api/models"


def _useful_tags(raw_tags: list) -> list[str]:
    skip_prefixes = (
        "dataset:", "arxiv:", "base_model:", "license:", "region:", "deploy:",
        "endpoints_", "autotrain_", "model-index", "eval-results", "4-bit", "8-bit",
    )
    out = []
    for tag in raw_tags or []:
        if not isinstance(tag, str):
            continue
        low = tag.lower()
        if any(low.startswith(p) for p in skip_prefixes):
            continue
        if low in ("safetensors", "pytorch", "tf", "rust", "onnx", "openvino", "transformers", "sentence-transformers", "en"):
            continue
        out.append(tag)
    return out


def _readme_url(model_id: str) -> str:
    return f"https://huggingface.co/{http.quote(model_id, safe='/')}/raw/main/README.md"


def _card_text(model_id: str) -> tuple[dict, str]:
    raw = http.get_text(_readme_url(model_id), timeout=25, retries=1, accept="text/plain, */*")
    meta, body = util.split_frontmatter(raw)
    text = util.markdown_to_text(body)
    return meta, text


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[LIST_API])
    count = 45 if quick else 200
    params = {"limit": str(count), "sort": "downloads", "direction": "-1"}
    try:
        models = http.get_json(http.with_query(LIST_API, params), timeout=45, retries=2)
    except Exception as exc:
        raise RuntimeError(f"Hugging Face list failed: {str(exc)[:160]}") from exc
    models = [m for m in models if isinstance(m, dict) and m.get("id") and not m.get("private")]
    card_targets = [m["id"] for m in models[: (8 if quick else 70)]]
    cards, errors = safe_parallel(card_targets, _card_text, workers=6)
    for err in errors[:5]:
        result.errors.append(f"card: {err[:120]}")
    cards_by_id = {model_id: card for model_id, card in zip(card_targets, cards) if card}
    for model in models:
        model_id = model["id"]
        author = model_id.split("/", 1)[0] if "/" in model_id else "huggingface"
        pipeline = model.get("pipeline_tag") or ""
        library = model.get("library_name") or ""
        card_meta, card_text = cards_by_id.get(model_id, ({}, ""))
        raw_tags = model.get("tags") or []
        tags = [t for t in [pipeline, library, *_useful_tags(raw_tags), "huggingface", "model"] if t]
        description = util.clean_inline(card_meta.get("description") or "", 340)
        summary = description or util.first_meaningful_paragraph(card_text, 340)
        if not summary:
            bits = [b for b in [pipeline.replace("-", " ") if pipeline else "", f"by {author}" if author else ""] if b]
            summary = "Hugging Face model" + (": " + " · ".join(bits) if bits else ".") + "."
        text_parts = []
        header_bits = []
        if pipeline:
            header_bits.append(f"Task: {pipeline.replace('-', ' ')}")
        if library:
            header_bits.append(f"Library: {library}")
        header_bits.append(f"Author: {author}")
        if header_bits:
            text_parts.append(" · ".join(header_bits))
        if card_text:
            text_parts.append(card_text)
        meta = {
            "modelId": model_id,
            "pipelineTag": pipeline,
            "library": library,
            "gated": model.get("gated"),
            "createdAt": model.get("createdAt") or "",
            "lastModified": model.get("lastModified") or "",
            "license": card_meta.get("license") or "",
            "datasets": card_meta.get("datasets") or "",
        }
        record = make_record(
            "huggingface",
            model_id,
            model_id,
            f"https://huggingface.co/{model_id}",
            summary=summary,
            text="\n\n".join(text_parts),
            author=author,
            published_at=model.get("createdAt") or "",
            updated_at=model.get("lastModified") or "",
            tags=tags,
            metrics={
                "downloads": int(model.get("downloads") or 0),
                "likes": int(model.get("likes") or 0),
            },
            meta=meta,
        )
        result.records.append(record)
    return result
