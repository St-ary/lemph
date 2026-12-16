"""Daily weather lookups powered by the public Open-Meteo API (no API key)."""

from __future__ import annotations

import threading
import time

from . import http, util

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CACHE_TTL = 600.0
MAX_CACHE = 256

_CACHE: dict[str, tuple[float, dict]] = {}
_LOCK = threading.Lock()

_WMO_LABELS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    91: "Slight thunderstorm",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


class WeatherError(Exception):
    def __init__(self, message: str, status: int = 502) -> None:
        super().__init__(message)
        self.status = status


def weather_code_label(code: int | None) -> str:
    try:
        value = int(code)
    except (TypeError, ValueError):
        return "Current conditions"
    return _WMO_LABELS.get(value, "Current conditions")


def _num(value, digits: int = 1):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    rounded = round(number, digits)
    return int(rounded) if rounded == int(rounded) else rounded


def _cleanup_cache(now: float) -> None:
    stale = [key for key, (expires, _) in _CACHE.items() if expires <= now]
    for key in stale:
        _CACHE.pop(key, None)
    if len(_CACHE) > MAX_CACHE:
        for key in sorted(_CACHE, key=lambda k: _CACHE[k][0])[: len(_CACHE) - MAX_CACHE]:
            _CACHE.pop(key, None)


def weather_payload(raw_query: str) -> dict:
    query = " ".join(str(raw_query or "").split())[:80].strip()
    if len(query) < 2:
        raise WeatherError("Enter a city name, for example: weather London.", 400)
    key = query.casefold()
    now = time.monotonic()
    with _LOCK:
        cached = _CACHE.get(key)
        if cached and cached[0] > now:
            return cached[1]

    try:
        geo = http.get_json(
            http.with_query(GEO_URL, {"name": query, "count": "1", "language": "en", "format": "json"}),
            timeout=10,
            retries=1,
            ua=http.USER_AGENT,
            accept="application/json",
        )
    except Exception as exc:
        raise WeatherError("Weather service is unavailable right now. Try again in a moment.", 502) from exc
    results = geo.get("results") if isinstance(geo, dict) else None
    if not results:
        raise WeatherError(f'Could not find "{query}". Try a city name like "weather London".', 404)
    place = results[0] if isinstance(results[0], dict) else {}
    try:
        lat = float(place.get("latitude"))
        lon = float(place.get("longitude"))
    except (TypeError, ValueError) as exc:
        raise WeatherError("Weather service returned an invalid location.", 502) from exc

    try:
        forecast = http.get_json(
            http.with_query(
                FORECAST_URL,
                {
                    "latitude": f"{lat:.4f}",
                    "longitude": f"{lon:.4f}",
                    "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                    "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                    "timezone": "auto",
                    "forecast_days": "3",
                },
            ),
            timeout=10,
            retries=1,
            ua=http.USER_AGENT,
            accept="application/json",
        )
    except Exception as exc:
        raise WeatherError("Weather service is unavailable right now. Try again in a moment.", 502) from exc
    if not isinstance(forecast, dict):
        raise WeatherError("Weather service returned an empty forecast.", 502)

    current_raw = forecast.get("current") if isinstance(forecast.get("current"), dict) else {}
    current_code = current_raw.get("weather_code")
    current = {
        "time": str(current_raw.get("time") or ""),
        "temperature": _num(current_raw.get("temperature_2m")),
        "feelsLike": _num(current_raw.get("apparent_temperature")),
        "humidity": _num(current_raw.get("relative_humidity_2m"), 0),
        "wind": _num(current_raw.get("wind_speed_10m")),
        "code": int(current_code) if isinstance(current_code, (int, float)) else None,
        "condition": weather_code_label(current_code),
    }
    daily_raw = forecast.get("daily") if isinstance(forecast.get("daily"), dict) else {}
    dates = daily_raw.get("time") if isinstance(daily_raw.get("time"), list) else []
    codes = daily_raw.get("weather_code") if isinstance(daily_raw.get("weather_code"), list) else []
    highs = daily_raw.get("temperature_2m_max") if isinstance(daily_raw.get("temperature_2m_max"), list) else []
    lows = daily_raw.get("temperature_2m_min") if isinstance(daily_raw.get("temperature_2m_min"), list) else []
    rain = daily_raw.get("precipitation_probability_max") if isinstance(daily_raw.get("precipitation_probability_max"), list) else []
    daily = []
    for idx, date in enumerate(dates[:3]):
        code = codes[idx] if idx < len(codes) else None
        daily.append({
            "date": str(date or ""),
            "code": int(code) if isinstance(code, (int, float)) else None,
            "condition": weather_code_label(code),
            "high": _num(highs[idx]) if idx < len(highs) else None,
            "low": _num(lows[idx]) if idx < len(lows) else None,
            "precipitation": _num(rain[idx], 0) if idx < len(rain) else None,
        })

    payload = {
        "query": query,
        "location": {
            "name": str(place.get("name") or query),
            "admin1": str(place.get("admin1") or ""),
            "country": str(place.get("country") or ""),
            "countryCode": str(place.get("country_code") or ""),
            "timezone": str(forecast.get("timezone") or place.get("timezone") or ""),
        },
        "units": {"temperature": "°C", "wind": "km/h"},
        "current": current,
        "daily": daily,
        "source": {"name": "Open-Meteo", "url": "https://open-meteo.com/"},
        "fetchedAt": util.iso_now(),
    }
    with _LOCK:
        _CACHE[key] = (time.monotonic() + CACHE_TTL, payload)
        _cleanup_cache(time.monotonic())
    return payload
