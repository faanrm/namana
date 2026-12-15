"""Nearby places service using OpenStreetMap Overpass API."""

from __future__ import annotations

import json
import math
import os
import urllib.parse
import urllib.request
from typing import Any

OSM_CATEGORY_TAGS: dict[str, str] = {
    "pharmacy": '["amenity"="pharmacy"]',
    "grocery": '["shop"~"supermarket|convenience|grocery"]',
    "hospital": '["amenity"~"hospital|clinic"]',
    "bakery": '["shop"="bakery"]',
    "bank": '["amenity"="bank"]',
    "restaurant": '["amenity"~"restaurant|fast_food|cafe"]',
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
    "food": "restaurant",
    "eat": "restaurant",
    "lunch": "restaurant",
    "dinner": "restaurant",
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
    radius_m: int = 15000,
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

    query = f"[out:json][timeout:10];nwr{osm_filter}(around:{radius_m},{lat},{lon});out center 10;"
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    try:
        req = urllib.request.Request(
            "https://overpass-api.de/api/interpreter",
            data=data,
            headers={"User-Agent": "NamanaAssistant/1.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        elements = payload.get("elements", [])
        places = []
        for el in elements:
            tags = el.get("tags", {})
            name = tags.get("name", f"Unnamed {cat}")
            el_lat = el.get("lat") or el.get("center", {}).get("lat")
            el_lon = el.get("lon") or el.get("center", {}).get("lon")
            if el_lat is None or el_lon is None:
                continue
            dist = _haversine_m(lat, lon, el_lat, el_lon)
            places.append({"name": name, "distance_m": dist, "lat": el_lat, "lon": el_lon})

        places.sort(key=lambda p: p["distance_m"])
        if not places:
            places = _search_nominatim(cat, lat, lon)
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
        places = _search_nominatim(cat, lat, lon)
        if places:
            formatted = "; ".join(f"{p['name']} ({p['distance_m']} m)" for p in places[:5])
            return {
                "status": "ok",
                "message": f"Nearby {cat} from your position: {formatted}.",
                "data": places[:5],
            }
        return {
            "status": "error",
            "message": f"Could not query nearby {cat} for your position: {exc}",
            "data": [],
        }


def _search_nominatim(category: str, lat: float, lon: float) -> list[dict[str, Any]]:
    """Fallback to OpenStreetMap Nominatim search around (lat, lon)."""
    delta = 0.08
    viewbox = f"{lon - delta},{lat + delta},{lon + delta},{lat - delta}"
    url = (
        f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(category)}"
        f"&format=json&limit=5&bounded=1&viewbox={viewbox}"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "NamanaAssistant/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        results = []
        for item in items:
            ilat, ilon = float(item["lat"]), float(item["lon"])
            name = item.get("display_name", category).split(",")[0]
            results.append({"name": name, "distance_m": _haversine_m(lat, lon, ilat, ilon), "lat": ilat, "lon": ilon})
        results.sort(key=lambda p: p["distance_m"])
        return results
    except Exception:
        return []


def get_current_location(lat: float | None = None, lon: float | None = None) -> dict[str, Any]:
    """Reverse-geocode the user's GPS coordinates into a human-readable address."""
    if lat is None or lon is None:
        return {
            "status": "missing_location",
            "message": "I need your GPS location to tell you where you are.",
        }
    url = f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lon}&format=json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "NamanaAssistant/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        address = payload.get("display_name") or f"{lat:.4f}, {lon:.4f}"
        return {
            "status": "ok",
            "message": f"You are currently near: {address}.",
            "data": {"lat": lat, "lon": lon, "address": address},
        }
    except Exception:
        return {
            "status": "ok",
            "message": f"Your current GPS coordinates are {lat:.4f}, {lon:.4f}.",
            "data": {"lat": lat, "lon": lon},
        }


def find_place_by_name(destination: str, lat: float | None = None, lon: float | None = None) -> dict[str, Any]:
    """Find a specific destination by name so the map can draw an itinerary from the user's GPS."""
    if lat is None or lon is None:
        return {
            "status": "missing_location",
            "message": "I need your GPS location to calculate a route.",
            "data": [],
        }
    places = _search_nominatim(destination, lat, lon)
    if not places:
        return {
            "status": "not_found",
            "message": f"I could not find '{destination}' near your location.",
            "data": [],
        }
    best = places[0]
    return {
        "status": "ok",
        "message": f"Found {best['name']} ({best['distance_m']} m away). Showing the route on the map.",
        "data": places[:3],
    }
