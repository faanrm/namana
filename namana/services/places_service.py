"""Nearby places service using OpenStreetMap Overpass API."""

from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request
from typing import Any

OSM_CATEGORY_TAGS: dict[str, str] = {
    "pharmacy": '["amenity"="pharmacy"]',
    "grocery": '["shop"~"supermarket|convenience|grocery"]',
    "hospital": '["amenity"~"hospital|clinic"]',
    "bakery": '["shop"="bakery"]',
    "bank": '["amenity"="bank"]',
    "restaurant": '["amenity"="restaurant"]',
}

CATEGORY_ALIASES: dict[str, str] = {
    "pharmacies": "pharmacy",
    "drugstore": "pharmacy",
    "supermarket": "grocery",
    "store": "grocery",
    "shop": "grocery",
    "clinic": "hospital",
    "doctor": "hospital",
    "bread": "bakery",
}


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    """Compute distance in meters between two GPS coordinates."""
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return int(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def find_nearby_places(
    category: str,
    lat: float | None = None,
    lon: float | None = None,
    radius_m: int = 1500,
) -> dict[str, Any]:
    """Find real nearby places around the user's GPS position."""
    if lat is None or lon is None:
        return {
            "status": "missing_location",
            "message": "I need your GPS location (latitude and longitude) to find nearby places.",
            "data": [],
        }

    cat = CATEGORY_ALIASES.get(category.strip().lower(), category.strip().lower())
    osm_filter = OSM_CATEGORY_TAGS.get(cat)
    if not osm_filter:
        available = ", ".join(sorted(OSM_CATEGORY_TAGS.keys()))
        return {
            "status": "not_found",
            "message": f"Unsupported place category '{category}'. Try: {available}.",
            "data": [],
        }

    query = f"[out:json][timeout:10];node{osm_filter}(around:{radius_m},{lat},{lon});out body 5;"
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    try:
        req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=data, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        elements = payload.get("elements", [])
        places = []
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name", f"Unnamed {cat}")
            dist = _haversine_m(lat, lon, el["lat"], el["lon"])
            places.append({"name": name, "distance_m": dist, "lat": el["lat"], "lon": el["lon"]})

        places.sort(key=lambda p: p["distance_m"])
        if not places:
            return {
                "status": "not_found",
                "message": f"No {cat} found within {radius_m} m of your position.",
                "data": [],
            }

        formatted = "; ".join(f"{p['name']} ({p['distance_m']} m)" for p in places[:5])
        return {
            "status": "ok",
            "message": f"Nearby {cat} from your position: {formatted}.",
            "data": places[:5],
        }
    except Exception as exc:
        return {
            "status": "error",
            "message": f"Could not query nearby {cat} for your position: {exc}",
            "data": [],
        }
