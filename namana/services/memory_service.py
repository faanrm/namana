"""Memory service for reminders, notes, shopping list, saved objects, and daily briefing."""

from __future__ import annotations

from typing import Any

from namana.services.storage_service import NamanaStorage
from namana.services.weather_service import get_weather_forecast


def create_reminder(storage: NamanaStorage, text: str, when: str = "unspecified") -> dict[str, Any]:
    record = storage.add_reminder(text=text, when=when)
    return {
        "status": "ok",
        "message": f"Reminder saved: '{record['text']}' ({record['when']}).",
        "data": record,
    }


def create_note(storage: NamanaStorage, text: str) -> dict[str, Any]:
    record = storage.add_note(text=text)
    return {
        "status": "ok",
        "message": f"Note saved: '{record['text']}'.",
        "data": record,
    }


def add_to_shopping_list(storage: NamanaStorage, item: str, quantity: str = "1") -> dict[str, Any]:
    record = storage.add_shopping_item(item_name=item, quantity=quantity)
    return {
        "status": "ok",
        "message": f"Added {record['quantity']} x '{record['item']}' to your shopping list.",
        "data": record,
    }


def remove_from_shopping_list(storage: NamanaStorage, item: str) -> dict[str, Any]:
    removed = storage.remove_shopping_item(item_name=item)
    if removed:
        return {"status": "ok", "message": f"Removed '{item}' from your shopping list."}
    return {"status": "not_found", "message": f"Could not find '{item}' on your shopping list."}


def get_shopping_list(storage: NamanaStorage) -> dict[str, Any]:
    items = storage.list_shopping_items()
    if not items:
        return {"status": "ok", "message": "Your shopping list is empty.", "data": []}
    summary = ", ".join(f"{it['item']} ({it['quantity']})" for it in items)
    return {"status": "ok", "message": f"Shopping list: {summary}.", "data": items}


def save_object(storage: NamanaStorage, object_name: str, location: str) -> dict[str, Any]:
    record = storage.save_object_location(object_name=object_name, location=location)
    return {
        "status": "ok",
        "message": f"Got it! I saved that your {record['object']} is in/on: {record['location']}.",
        "data": record,
    }


def find_saved_object(storage: NamanaStorage, object_name: str) -> dict[str, Any]:
    matches = storage.find_object(query=object_name)
    if matches:
        best = matches[0]
        return {
            "status": "ok",
            "message": f"Your {best['object']} was last saved at: {best['location']}.",
            "data": matches,
        }

    all_objects = storage.list_objects()
    if all_objects:
        names = ", ".join(f"{o['object']} ({o['location']})" for o in all_objects)
        return {
            "status": "ok",
            "message": f"I couldn't find '{object_name}', here are all your saved objects: {names}.",
            "data": all_objects,
        }

    return {
        "status": "not_found",
        "message": f"I don't have any saved objects yet.",
        "data": [],
    }


def get_daily_briefing(
    storage: NamanaStorage,
    lat: float | None = None,
    lon: float | None = None,
) -> dict[str, Any]:
    reminders = storage.list_reminders()
    shopping = storage.list_shopping_items()
    objects = storage.get_state().get("objects", [])

    parts = [
        f"Good day. I am Namana. You have {len(reminders)} reminder(s) and {len(shopping)} item(s) on your shopping list."
    ]
    if lat is not None and lon is not None:
        weather = get_weather_forecast(day="today", lat=lat, lon=lon)
        if weather.get("status") == "ok":
            parts.append(weather["message"])
    if objects:
        parts.append(f"I am also keeping track of {len(objects)} saved object(s) for you.")

    return {
        "status": "ok",
        "message": " ".join(parts),
        "data": {
            "reminders_count": len(reminders),
            "shopping_count": len(shopping),
            "objects_count": len(objects),
        },
    }
