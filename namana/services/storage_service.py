"""JSON-based persistence service for Namana."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DATA_PATH = Path("data/namana_data.json")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_state() -> dict[str, Any]:
    return {
        "reminders": [],
        "medications": [],
        "checkins": [],
        "emergency_contacts": [],
        "notes": [],
        "shopping_list": [],
        "objects": [],
        "user_locations": [],
        "history": [],
    }


class NamanaStorage:
    """Simple JSON file storage for reminders, notes, shopping list, objects, and history."""

    def __init__(self, file_path: str | Path = DEFAULT_DATA_PATH) -> None:
        self.file_path = Path(file_path)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self._write(_default_state())

    def _read(self) -> dict[str, Any]:
        try:
            with self.file_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            data = _default_state()
            self._write(data)
            return data

        defaults = _default_state()
        for key, default_val in defaults.items():
            if key not in data or not isinstance(data[key], list):
                data[key] = list(default_val)
        return data

    def _write(self, data: dict[str, Any]) -> None:
        with self.file_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def get_state(self) -> dict[str, Any]:
        return self._read()

    def add_reminder(self, text: str, when: str = "unspecified") -> dict[str, Any]:
        data = self._read()
        item = {
            "id": len(data["reminders"]) + 1,
            "text": text.strip(),
            "when": when.strip() or "unspecified",
            "done": False,
            "created_at": _utc_now_iso(),
        }
        data["reminders"].append(item)
        self._write(data)
        return item

    def list_reminders(self) -> list[dict[str, Any]]:
        return self._read()["reminders"]

    def add_note(self, text: str) -> dict[str, Any]:
        data = self._read()
        item = {
            "id": len(data["notes"]) + 1,
            "text": text.strip(),
            "created_at": _utc_now_iso(),
        }
        data["notes"].append(item)
        self._write(data)
        return item

    def list_notes(self) -> list[dict[str, Any]]:
        return self._read()["notes"]

    def add_shopping_item(self, item_name: str, quantity: str = "1") -> dict[str, Any]:
        data = self._read()
        item = {
            "id": len(data["shopping_list"]) + 1,
            "item": item_name.strip(),
            "quantity": quantity.strip() or "1",
            "bought": False,
            "created_at": _utc_now_iso(),
        }
        data["shopping_list"].append(item)
        self._write(data)
        return item

    def remove_shopping_item(self, item_name: str) -> bool:
        data = self._read()
        target = item_name.strip().lower()
        for idx, entry in enumerate(data["shopping_list"]):
            if target in entry["item"].lower():
                data["shopping_list"].pop(idx)
                self._write(data)
                return True
        return False

    def list_shopping_items(self) -> list[dict[str, Any]]:
        return self._read()["shopping_list"]

    def save_object_location(
        self,
        object_name: str,
        location: str,
        image_url: str | None = None,
    ) -> dict[str, Any]:
        data = self._read()
        normalized = object_name.strip().lower()
        now = _utc_now_iso()
        for entry in data["objects"]:
            if entry["object"].strip().lower() == normalized:
                entry["location"] = location.strip()
                if image_url is not None:
                    entry["image_url"] = image_url
                entry["updated_at"] = now
                self._write(data)
                return entry

        record = {
            "id": len(data["objects"]) + 1,
            "object": object_name.strip(),
            "location": location.strip(),
            "image_url": image_url,
            "updated_at": now,
        }
        data["objects"].append(record)
        self._write(data)
        return record

    def list_objects(self) -> list[dict[str, Any]]:
        return self._read()["objects"]

    def find_object(self, query: str) -> list[dict[str, Any]]:
        target = query.strip().lower()
        objects = self._read()["objects"]
        return [
            entry
            for entry in objects
            if target in entry["object"].lower() or entry["object"].lower() in target
        ]

    def log_history(self, user_input: str, intent: str, response: str, confirmed: bool) -> dict[str, Any]:
        data = self._read()
        entry = {
            "timestamp": _utc_now_iso(),
            "user_input": user_input,
            "intent": intent,
            "response": response,
            "confirmed": confirmed,
        }
        data["history"].append(entry)
        self._write(data)
        return entry

    def add_medication(self, medicine: str, schedule: str) -> dict[str, Any]:
        data = self._read()
        record = {
            "id": len(data["medications"]) + 1,
            "medicine": medicine.strip(),
            "schedule": schedule.strip() or "daily",
            "created_at": _utc_now_iso(),
        }
        data["medications"].append(record)
        self._write(data)
        return record

    def list_medications(self) -> list[dict[str, Any]]:
        return self._read()["medications"]

    def set_emergency_contact(self, name: str, phone: str) -> dict[str, Any]:
        data = self._read()
        record = {
            "id": len(data["emergency_contacts"]) + 1,
            "name": name.strip(),
            "phone": phone.strip(),
            "updated_at": _utc_now_iso(),
        }
        data["emergency_contacts"] = [record]
        self._write(data)
        return record

    def get_emergency_contact(self) -> dict[str, Any] | None:
        contacts = self._read()["emergency_contacts"]
        return contacts[0] if contacts else None

    def add_checkin(self, status: str = "ok") -> dict[str, Any]:
        data = self._read()
        record = {
            "timestamp": _utc_now_iso(),
            "date": datetime.now(timezone.utc).date().isoformat(),
            "status": status,
        }
        data["checkins"].append(record)
        self._write(data)
        return record

    def has_checked_in_today(self) -> bool:
        today = datetime.now(timezone.utc).date().isoformat()
        return any(c.get("date") == today for c in self._read()["checkins"])

    def save_user_location(self, lat: float, lon: float) -> dict[str, Any]:
        data = self._read()
        record = {"lat": lat, "lon": lon, "updated_at": _utc_now_iso()}
        data["user_locations"].append(record)
        self._write(data)
        return record

    def get_last_user_location(self) -> tuple[float, float] | None:
        locs = self._read()["user_locations"]
        if not locs:
            return None
        last = locs[-1]
        return float(last["lat"]), float(last["lon"])
