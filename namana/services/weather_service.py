"""Live weather service using Open-Meteo API."""

from __future__ import annotations

import json
import urllib.request
from typing import Any


def get_weather_forecast(
    day: str = "today",
    lat: float | None = None,
    lon: float | None = None,
) -> dict[str, Any]:
    """Fetch real weather forecast from Open-Meteo for the user's GPS position."""
    if lat is None or lon is None:
        return {
            "status": "missing_location",
            "message": "I need your GPS location (latitude and longitude) to check the weather.",
        }

    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
        "&timezone=auto"
    )
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        idx = 1 if day.strip().lower() == "tomorrow" else 0
        daily = payload.get("daily", {})
        t_max = daily.get("temperature_2m_max", [None])[idx]
        t_min = daily.get("temperature_2m_min", [None])[idx]
        rain = daily.get("precipitation_probability_max", [None])[idx]
        current_temp = payload.get("current", {}).get("temperature_2m")
        return {
            "status": "ok",
            "message": (
                f"Weather at your position ({lat:.4f}, {lon:.4f}) for {day}: "
                f"current {current_temp}°C, min {t_min}°C / max {t_max}°C, rain chance {rain}%."
            ),
            "data": {
                "lat": lat,
                "lon": lon,
                "day": day,
                "current_temp_c": current_temp,
                "temp_min_c": t_min,
                "temp_max_c": t_max,
                "rain_chance_pct": rain,
            },
        }
    except Exception as exc:
        return {
            "status": "error",
            "message": f"Could not fetch live weather for your position: {exc}",
        }
