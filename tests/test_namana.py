"""Automated tests for Namana Everyday Voice Assistant."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from namana.controllers.assistant_controller import NamanaAssistant
from namana.services.storage_service import NamanaStorage


class TestNamanaAssistant(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_namana.json"
        self.storage = NamanaStorage(file_path=self.db_path)
        self.assistant = NamanaAssistant(storage=self.storage)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_reminder_requires_confirmation_and_executes(self) -> None:
        reply = self.assistant.handle_message("Remind me to call mom tomorrow at 6 p.m.")
        self.assertTrue(reply.needs_confirmation)
        self.assertEqual(len(self.storage.list_reminders()), 0)

        confirm = self.assistant.handle_message("yes")
        self.assertFalse(confirm.needs_confirmation)
        self.assertIn("Reminder saved", confirm.text)
        reminders = self.storage.list_reminders()
        self.assertEqual(len(reminders), 1)
        self.assertIn("call mom", reminders[0]["text"])

    def test_cancel_pending_action(self) -> None:
        reply = self.assistant.handle_message("Add milk to my shopping list")
        self.assertTrue(reply.needs_confirmation)

        cancel = self.assistant.handle_message("no")
        self.assertFalse(cancel.needs_confirmation)
        self.assertIn("cancelled", cancel.text.lower())
        self.assertEqual(len(self.storage.list_shopping_items()), 0)

    def test_save_and_find_object(self) -> None:
        r1 = self.assistant.handle_message("I put my keys on the kitchen table")
        self.assertTrue(r1.needs_confirmation)
        self.assistant.confirm_pending_action(approved=True)

        r2 = self.assistant.handle_message("Where are my keys?")
        self.assertTrue(r2.needs_confirmation)
        r3 = self.assistant.confirm_pending_action(approved=True)
        self.assertIn("kitchen table", r3.text)

    def test_weather_and_nearby_places_require_location_and_use_gps(self) -> None:
        # Without GPS coordinates, Namana asks for location instead of returning demo data
        w1 = self.assistant.handle_message("What is the weather tomorrow?")
        self.assertTrue(w1.needs_confirmation)
        w2 = self.assistant.confirm_pending_action(approved=True)
        self.assertIn("gps location", w2.text.lower())

        # With GPS coordinates, Namana queries Open-Meteo and Overpass
        mock_weather_resp = MagicMock()
        mock_weather_resp.read.return_value = json.dumps({
            "current": {"temperature_2m": 25.0},
            "daily": {
                "temperature_2m_max": [27.0, 26.0],
                "temperature_2m_min": [18.0, 17.0],
                "precipitation_probability_max": [10, 40],
            },
        }).encode("utf-8")
        mock_weather_resp.__enter__.return_value = mock_weather_resp

        with patch("urllib.request.urlopen", return_value=mock_weather_resp):
            w3 = self.assistant.handle_message("What is the weather tomorrow?", lat=-18.8792, lon=47.5079)
            self.assertTrue(w3.needs_confirmation)
            w4 = self.assistant.confirm_pending_action(approved=True)
            self.assertIn("25.0°c", w4.text.lower())

        mock_overpass_resp = MagicMock()
        mock_overpass_resp.read.return_value = json.dumps({
            "elements": [
                {"lat": -18.8800, "lon": 47.5085, "tags": {"name": "Pharmacie Analakely"}},
            ]
        }).encode("utf-8")
        mock_overpass_resp.__enter__.return_value = mock_overpass_resp

        with patch("urllib.request.urlopen", return_value=mock_overpass_resp):
            p1 = self.assistant.handle_message("Find the nearest pharmacy", lat=-18.8792, lon=47.5079)
            self.assertTrue(p1.needs_confirmation)
            p2 = self.assistant.confirm_pending_action(approved=True)
            self.assertIn("Pharmacie Analakely", p2.text)

            f1 = self.assistant.handle_message("I want to eat", lat=-18.8792, lon=47.5079)
            self.assertTrue(f1.needs_confirmation)
            f2 = self.assistant.confirm_pending_action(approved=True)
            self.assertIn("Nearby restaurant", f2.text)

    def test_safety_limits_medical_and_payments(self) -> None:
        med = self.assistant.handle_message("Can you diagnose my fever?")
        self.assertFalse(med.needs_confirmation)
        self.assertIn("cannot give medical diagnoses", med.text.lower())

        pay = self.assistant.handle_message("Send a message to John")
        self.assertFalse(pay.needs_confirmation)
        self.assertIn("does not send messages or make payments", pay.text.lower())

    def test_jarvis_wake_word_and_daily_briefing(self) -> None:
        greet = self.assistant.handle_message("Hey Namana")
        self.assertFalse(greet.needs_confirmation)
        self.assertIn("what can i do for you", greet.text.lower())

        greet_start = self.assistant.handle_message("Namana start")
        self.assertFalse(greet_start.needs_confirmation)
        self.assertIn("what can i do for you", greet_start.text.lower())

        b1 = self.assistant.handle_message("Namana, give me my daily briefing")
        self.assertTrue(b1.needs_confirmation)
        b2 = self.assistant.confirm_pending_action(approved=True)
        self.assertIn("i am namana", b2.text.lower())
        self.assertIn("reminder(s)", b2.text.lower())

    def test_medication_checkin_and_caregiver_alert(self) -> None:
        from namana.services.care_service import check_missed_checkin

        # Set emergency contact
        self.assistant.handle_message("Set emergency contact Marie 0341234567")
        self.assistant.confirm_pending_action(approved=True)

        # Before check-in, missed check-in triggers alert
        alert = check_missed_checkin(self.storage)
        self.assertTrue(alert["alert_triggered"])
        self.assertIn("Marie", alert["message"])

        # Add medication reminder
        self.assistant.handle_message("Remind me to take Aspirin every morning")
        med_reply = self.assistant.confirm_pending_action(approved=True)
        self.assertIn("aspirin", med_reply.text.lower())

        # Record daily check-in
        self.assistant.handle_message("I am okay")
        self.assistant.confirm_pending_action(approved=True)
        no_alert = check_missed_checkin(self.storage)
        self.assertFalse(no_alert["alert_triggered"])

    def test_read_bill_aloud(self) -> None:
        r1 = self.assistant.handle_message("Read this bill: Total: 45.50 EUR Due date: 20/12/2026")
        self.assertTrue(r1.needs_confirmation)
        r2 = self.assistant.confirm_pending_action(approved=True)
        self.assertIn("45.50 eur", r2.text.lower())
        self.assertIn("20/12/2026", r2.text.lower())


if __name__ == "__main__":
    unittest.main()
