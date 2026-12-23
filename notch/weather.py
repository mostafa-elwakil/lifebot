"""Free weather lookup via Open-Meteo (no API key required)."""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

# WMO weather interpretation codes -> (label, glyph)
WMO_CODES = {
    0: ("Clear sky", "☀"),
    1: ("Mainly clear", "🌤"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁"),
    45: ("Fog", "🌫"),
    48: ("Rime fog", "🌫"),
    51: ("Light drizzle", "🌦"),
    53: ("Drizzle", "🌦"),
    55: ("Dense drizzle", "🌧"),
    56: ("Freezing drizzle", "🌧"),
    57: ("Freezing drizzle", "🌧"),
    61: ("Light rain", "🌦"),
    63: ("Rain", "🌧"),
    65: ("Heavy rain", "🌧"),
    66: ("Freezing rain", "🌧"),
    67: ("Freezing rain", "🌧"),
    71: ("Light snow", "🌨"),
    73: ("Snow", "❄"),
    75: ("Heavy snow", "❄"),
    77: ("Snow grains", "🌨"),
    80: ("Rain showers", "🌦"),
    81: ("Rain showers", "🌧"),
    82: ("Violent showers", "⛈"),
    85: ("Snow showers", "🌨"),
    86: ("Snow showers", "❄"),
    95: ("Thunderstorm", "⛈"),
    96: ("Thunderstorm", "⛈"),
    99: ("Thunderstorm", "⛈"),
}


def describe_code(code) -> tuple[str, str]:
    try:
        return WMO_CODES.get(int(code), ("Weather", "🌡"))
    except (TypeError, ValueError):
        return ("Weather", "🌡")


def _get_json(url: str, params: dict, timeout: float) -> dict:
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        f"{url}?{query}",
        headers={"User-Agent": "RakezNotch/0.1"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.loads(res.read().decode("utf-8") or "{}")


def geocode_city(city: str, timeout: float = 6.0) -> dict | None:
    city = (city or "").strip()
    if not city:
        return None
    try:
        data = _get_json(GEOCODE_URL, {
            "name": city, "count": 1, "language": "en", "format": "json",
        }, timeout)
    except Exception:
        return None
    results = data.get("results") if isinstance(data, dict) else None
    if not results:
        return None
    first = results[0]
    try:
        return {
            "name": str(first.get("name") or city),
            "country": str(first.get("country") or ""),
            "lat": float(first["latitude"]),
            "lon": float(first["longitude"]),
        }
    except Exception:
        return None


def fetch_weather(city: str = "", lat: float | str | None = None,
                  lon: float | str | None = None,
                  timeout: float = 6.0) -> dict:
    """Return current weather.  Never raises: failures come back as ok=False."""
    place = None
    try:
        if lat not in (None, "") and lon not in (None, ""):
            lat_f, lon_f = float(lat), float(lon)
            place = {"name": city or f"{lat_f:.2f}, {lon_f:.2f}", "lat": lat_f, "lon": lon_f}
        elif city:
            place = geocode_city(city, timeout=timeout)
            if place is None:
                return {"ok": False, "error": f"City not found: {city}"}
        else:
            return {"ok": False, "error": "Set a city in Settings"}
        data = _get_json(FORECAST_URL, {
            "latitude": place["lat"],
            "longitude": place["lon"],
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code",
            "timezone": "auto",
        }, timeout)
        current = data.get("current") or {}
        code = current.get("weather_code")
        label, glyph = describe_code(code)
        return {
            "ok": True,
            "city": place["name"],
            "temp": round(float(current.get("temperature_2m")), 1),
            "feels": round(float(current.get("apparent_temperature")), 1)
            if current.get("apparent_temperature") is not None else None,
            "humidity": current.get("relative_humidity_2m"),
            "code": code,
            "label": label,
            "glyph": glyph,
            "ts": time.time(),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


__all__ = ["fetch_weather", "geocode_city", "describe_code", "WMO_CODES"]
