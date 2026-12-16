"""Open Food Facts connector — packaged food products, ingredients, and photos."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://world.openfoodfacts.org/api/v2/search"
FIELDS = "code,product_name,brands,categories,image_url,ingredients_text,nutrition_grades,countries_tags,url,quantity,labels"
QUERIES = [
    "snacks", "breakfast-cereals", "chocolates", "cheeses", "yogurts",
    "beverages", "breads", "pastas", "sauces", "frozen-foods",
    "coffees", "teas", "ice-creams", "biscuits", "baby-foods",
]
QUICK_QUERIES = QUERIES[:3]


def _parse_product(product: dict) -> dict | None:
    code = str(product.get("code") or "").strip()
    name = util.clean_plain(product.get("product_name") or "", max_chars=240, unescape=True)
    if not code or not name:
        return None
    brands = util.clean_inline(product.get("brands") or "", 200)
    categories = [c.strip() for c in str(product.get("categories") or "").split(",") if c.strip()]
    ingredients = util.clean_plain(product.get("ingredients_text") or "", max_chars=9000, unescape=False)
    grade = util.clean_inline(product.get("nutrition_grades") or "", 12).upper()
    quantity = util.clean_inline(product.get("quantity") or "", 80)
    labels = [x.strip() for x in str(product.get("labels") or "").split(",") if x.strip()]
    countries = [str(c).replace("en:", "").replace("-", " ").title() for c in (product.get("countries_tags") or [])[:8]]
    thumbnail = str(product.get("image_url") or "").strip()
    url = str(product.get("url") or f"https://world.openfoodfacts.org/product/{code}").strip()
    summary = f"{brands + ' ' if brands else ''}{name}"
    if categories:
        summary += f" — {categories[0]}"
    if quantity:
        summary += f" ({quantity})"
    if grade:
        summary += f". Nutri-Score {grade}."
    else:
        summary += "."
    if ingredients:
        summary += " Ingredients: " + util.truncate(ingredients, 180)
    text_bits = []
    if brands:
        text_bits.append(f"Brand: {brands}")
    if categories:
        text_bits.append("Categories: " + ", ".join(categories))
    if quantity:
        text_bits.append(f"Quantity: {quantity}")
    if grade:
        text_bits.append(f"Nutri-Score: {grade}")
    if labels:
        text_bits.append("Labels: " + ", ".join(labels[:8]))
    if countries:
        text_bits.append("Countries: " + ", ".join(countries))
    if ingredients:
        text_bits.append("Ingredients:\n" + ingredients)
    tags = [*categories[:5], *labels[:3], "product", "food", "shopping"]
    if brands:
        tags.extend(brands.split(",")[:2])
    meta = {
        "thumbnail": thumbnail,
        "code": code,
        "brands": brands,
        "categories": categories[:8],
        "nutritionGrade": grade,
        "quantity": quantity,
        "labels": labels[:8],
        "countries": countries,
        "site": "openfoodfacts.org",
    }
    return make_record(
        "openfoodfacts",
        code,
        name,
        url,
        summary=summary,
        text="\n\n".join(text_bits),
        author=brands or "Open Food Facts",
        tags=tags,
        meta=meta,
    )


def _fetch_query(spec: tuple[str, int]) -> list[dict]:
    category, page_size = spec
    params = {
        "categories_tags_en": category,
        "page_size": str(page_size),
        "fields": FIELDS,
        "sort_by": "popularity",
    }
    data = http.get_json(
        http.with_query(API, params),
        timeout=35,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    out = []
    for product in (data.get("products") or []) if isinstance(data, dict) else []:
        if isinstance(product, dict):
            record = _parse_product(product)
            if record:
                out.append(record)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    queries = QUICK_QUERIES if quick else QUERIES
    page_size = 6 if quick else 12
    if limit is not None:
        page_size = min(page_size, max(1, int(limit)))
    batches, errors = safe_parallel([(q, page_size) for q in queries], _fetch_query, workers=4)
    for err in errors[:6]:
        result.errors.append(f"search: {err[:110]}")
    seen: set[str] = set()
    for batch in batches:
        for record in batch or []:
            if record["external_id"] in seen:
                continue
            seen.add(record["external_id"])
            result.records.append(record)
    if limit is not None:
        result.records = result.records[: max(0, int(limit))]
    if not result.records:
        raise RuntimeError("Open Food Facts returned no products.")
    return result
