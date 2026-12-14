"""Assistant controller orchestrating wake word, safety, confirmation, and services."""

from __future__ import annotations

import re
from typing import Any

from namana.models.schemas import AssistantReply, PendingAction
from namana.services import care_service, document_service, memory_service, places_service, weather_service
from namana.services.intent_service import check_safety_limits, parse_intent
from namana.services.storage_factory import StorageBackend, get_storage

AFFIRMATIVE_WORDS = {"yes", "y", "yeah", "yep", "ok", "okay", "sure", "confirm", "approve", "do it", "proceed"}
NEGATIVE_WORDS = {"no", "n", "nope", "cancel", "stop", "abort", "nevermind", "never mind"}


class NamanaAssistant:
    """Orchestrates user requests, confirmation state, and service execution."""

    def __init__(self, storage: StorageBackend | None = None) -> None:
        self.storage = storage or get_storage()
        self.pending_action: PendingAction | None = None
        last_loc = self.storage.get_last_user_location()
        self.user_lat: float | None = last_loc[0] if last_loc else None
        self.user_lon: float | None = last_loc[1] if last_loc else None

    def set_location(self, lat: float | None, lon: float | None) -> None:
        if lat is not None and lon is not None:
            self.user_lat = lat
            self.user_lon = lon
            self.storage.save_user_location(lat=lat, lon=lon)

    def handle_message(
        self,
        user_text: str,
        lat: float | None = None,
        lon: float | None = None,
    ) -> AssistantReply:
        self.set_location(lat, lon)

        cleaned = user_text.strip()
        if not cleaned:
            return AssistantReply(text="I didn't catch that. Could you please repeat?")

        cleaned = re.sub(r"^(?:hey|ok|okay|bonjour|salut)?\s*namana[\s,!.:;-]*", "", cleaned, flags=re.IGNORECASE).strip()
        if not cleaned or cleaned.lower() in {"start", "wake up", "hello", "hi"}:
            return AssistantReply(text="What can I do for you?")

        lowered = cleaned.lower().strip(".,!? ")

        if self.pending_action is not None:
            if lowered in AFFIRMATIVE_WORDS:
                return self.confirm_pending_action(approved=True)
            if lowered in NEGATIVE_WORDS:
                return self.confirm_pending_action(approved=False)
            return AssistantReply(
                text=f"Please confirm first: {self.pending_action.summary}. Say 'yes' to proceed or 'no' to cancel.",
                needs_confirmation=True,
                pending_summary=self.pending_action.summary,
            )

        safety_block = check_safety_limits(lowered)
        if safety_block is not None:
            intent_label, msg = safety_block
            self.storage.log_history(cleaned, intent_label, msg, confirmed=False)
            return AssistantReply(text=msg)

        parsed = parse_intent(cleaned)
        if parsed is None:
            msg = (
                "I'm not sure what you'd like me to do. You can ask me to set a reminder, "
                "add to your shopping list, check the weather, find a nearby place, "
                "or remember where you put an object."
            )
            self.storage.log_history(cleaned, "unknown", msg, confirmed=False)
            return AssistantReply(text=msg)

        intent, args, summary = parsed
        self.pending_action = PendingAction(
            intent=intent,
            args=args,
            summary=summary,
            raw_input=cleaned,
        )
        return AssistantReply(
            text=f"At your service. I understood: {summary}. Shall I proceed?",
            needs_confirmation=True,
            pending_summary=summary,
        )

    def confirm_pending_action(self, approved: bool) -> AssistantReply:
        if self.pending_action is None:
            return AssistantReply(text="There is no pending action to confirm.")

        pending = self.pending_action
        self.pending_action = None

        if not approved:
            msg = "Okay, I cancelled that action."
            self.storage.log_history(pending.raw_input, pending.intent, msg, confirmed=False)
            return AssistantReply(text=msg)

        result = self._execute_tool(pending.intent, pending.args)
        msg = result.get("message", "Done.")
        self.storage.log_history(pending.raw_input, pending.intent, msg, confirmed=True)
        return AssistantReply(text=msg, needs_confirmation=False, action_result=result)

    def _execute_tool(self, intent: str, args: dict[str, Any]) -> dict[str, Any]:
        if intent == "create_reminder":
            return memory_service.create_reminder(self.storage, **args)
        if intent == "create_note":
            return memory_service.create_note(self.storage, **args)
        if intent == "add_to_shopping_list":
            return memory_service.add_to_shopping_list(self.storage, **args)
        if intent == "remove_from_shopping_list":
            return memory_service.remove_from_shopping_list(self.storage, **args)
        if intent == "get_shopping_list":
            return memory_service.get_shopping_list(self.storage)
        if intent == "get_weather_forecast":
            return weather_service.get_weather_forecast(lat=self.user_lat, lon=self.user_lon, **args)
        if intent == "find_nearby_places":
            return places_service.find_nearby_places(lat=self.user_lat, lon=self.user_lon, **args)
        if intent == "save_object":
            return memory_service.save_object(self.storage, **args)
        if intent == "find_saved_object":
            return memory_service.find_saved_object(self.storage, **args)
        if intent == "get_daily_briefing":
            return memory_service.get_daily_briefing(self.storage, lat=self.user_lat, lon=self.user_lon)
        if intent == "add_medication_reminder":
            return care_service.add_medication_reminder(self.storage, **args)
        if intent == "record_daily_checkin":
            return care_service.record_daily_checkin(self.storage, **args)
        if intent == "set_emergency_contact":
            return care_service.set_emergency_contact(self.storage, **args)
        if intent == "read_document_aloud":
            return document_service.summarize_for_speech(**args)
        return {"status": "error", "message": f"Unknown tool: {intent}"}
