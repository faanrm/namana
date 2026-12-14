"""Elderly care service: medication reminders, daily check-ins, and caregiver alerts."""

from __future__ import annotations

from typing import Any

from namana.services.storage_service import NamanaStorage


def add_medication_reminder(storage: NamanaStorage, medicine: str, schedule: str = "daily") -> dict[str, Any]:
    """Save a medication reminder."""
    record = storage.add_medication(medicine=medicine, schedule=schedule)
    return {
        "status": "ok",
        "message": f"Medication reminder saved: take '{record['medicine']}' ({record['schedule']}).",
        "data": record,
    }


def list_medication_reminders(storage: NamanaStorage) -> dict[str, Any]:
    """List all saved medication reminders."""
    meds = storage.list_medications()
    if not meds:
        return {"status": "ok", "message": "No medication reminders saved.", "data": []}
    summary = ", ".join(f"{m['medicine']} ({m['schedule']})" for m in meds)
    return {"status": "ok", "message": f"Medication schedule: {summary}.", "data": meds}


def set_emergency_contact(storage: NamanaStorage, name: str, phone: str) -> dict[str, Any]:
    """Save the caregiver / emergency contact to alert if a daily check-in is missed."""
    record = storage.set_emergency_contact(name=name, phone=phone)
    return {
        "status": "ok",
        "message": f"Emergency contact saved: {record['name']} ({record['phone']}).",
        "data": record,
    }


def record_daily_checkin(storage: NamanaStorage, status: str = "ok") -> dict[str, Any]:
    """Record that the user responded to their daily check-in."""
    record = storage.add_checkin(status=status)
    return {
        "status": "ok",
        "message": "Daily check-in recorded. Glad to hear you are doing well.",
        "data": record,
    }


def check_missed_checkin(storage: NamanaStorage) -> dict[str, Any]:
    """Check if today's check-in was missed and prepare an alert for the emergency contact."""
    if storage.has_checked_in_today():
        return {
            "status": "ok",
            "alert_triggered": False,
            "message": "Daily check-in is already completed for today. No alert needed.",
        }

    contact = storage.get_emergency_contact()
    if not contact:
        return {
            "status": "no_contact",
            "alert_triggered": True,
            "message": "Daily check-in missed, but no emergency contact is configured yet.",
        }

    return {
        "status": "alert",
        "alert_triggered": True,
        "message": (
            f"ALERT: No response to today's daily check-in. "
            f"Notifying emergency contact {contact['name']} at {contact['phone']}."
        ),
        "data": contact,
    }
