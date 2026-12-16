"""TheMealDB connector — recipes with ingredients, instructions, and photos."""

from __future__ import annotations

from .. import http, util
from ..normalize import make_record
from .base import ConnectorResult, safe_parallel

API = "https://www.themealdb.com/api/json/v1/1/search.php"
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def _parse_meal(meal: dict) -> dict | None:
    meal_id = str(meal.get("idMeal") or "").strip()
    title = util.clean_plain(meal.get("strMeal") or "", max_chars=240, unescape=True)
    if not meal_id or not title:
        return None
    category = util.clean_inline(meal.get("strCategory") or "", 80)
    area = util.clean_inline(meal.get("strArea") or meal.get("strCountry") or "", 100)
    tags_raw = [t.strip() for t in str(meal.get("strTags") or "").split(",") if t.strip()]
    instructions = util.clean_plain(meal.get("strInstructions") or "", max_chars=12000, unescape=False)
    ingredients: list[str] = []
    for idx in range(1, 21):
        ingredient = util.clean_inline(meal.get(f"strIngredient{idx}") or "", 100)
        measure = util.clean_inline(meal.get(f"strMeasure{idx}") or "", 60)
        if ingredient:
            ingredients.append(f"{measure} {ingredient}".strip())
    source = util.clean_inline(meal.get("strSource") or "", 500)
    youtube = util.clean_inline(meal.get("strYoutube") or "", 500)
    thumb = util.clean_inline(meal.get("strMealThumb") or "", 900)
    url = source if source.startswith(("http://", "https://")) else f"https://www.themealdb.com/meal/{meal_id}"
    descriptor = " ".join(x for x in (area, category.lower()) if x).strip()
    summary = f"{title} is a {descriptor + ' ' if descriptor else ''}recipe"
    if ingredients:
        summary += " with " + ", ".join(ingredients[:4])
    summary += "."
    text_bits = []
    if ingredients:
        text_bits.append("Ingredients:\n" + "\n".join(f"- {item}" for item in ingredients))
    if instructions:
        text_bits.append("Instructions:\n" + instructions)
    if source:
        text_bits.append(f"Source: {source}")
    if youtube:
        text_bits.append(f"Video: {youtube}")
    meta = {
        "thumbnail": thumb,
        "mealId": meal_id,
        "category": category,
        "area": area,
        "tags": tags_raw[:8],
        "youtube": youtube,
        "source": source,
        "site": "themealdb.com",
    }
    tags = [category, area, *tags_raw[:5], "recipe", "cooking", "food"]
    return make_record(
        "themealdb",
        meal_id,
        title,
        url,
        summary=summary,
        text="\n\n".join(text_bits),
        author="TheMealDB",
        tags=tags,
        meta=meta,
    )


def _fetch_letter(letter: str) -> list[dict]:
    data = http.get_json(
        http.with_query(API, {"f": letter}),
        timeout=25,
        retries=1,
        ua=http.USER_AGENT,
        accept="application/json",
    )
    meals = data.get("meals") if isinstance(data, dict) else []
    out = []
    for meal in meals or []:
        if isinstance(meal, dict):
            record = _parse_meal(meal)
            if record:
                out.append(record)
    return out


def fetch(*, quick: bool = False, limit: int | None = None) -> ConnectorResult:
    result = ConnectorResult(endpoints=[API])
    letters = LETTERS[:4] if quick else LETTERS
    if limit is not None:
        letters = LETTERS[: max(1, min(len(LETTERS), int(limit)))]
    batches, errors = safe_parallel(letters, _fetch_letter, workers=6)
    for err in errors[:6]:
        result.errors.append(f"letter: {err[:110]}")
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
        raise RuntimeError("TheMealDB returned no recipes.")
    return result
