"""Assistant controller orchestrating wake word, safety, confirmation, and services."""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any

from namana.models.schemas import AssistantReply, PendingAction
from namana.services import care_service, chat_service, document_service, memory_service, places_service, recipe_service, weather_service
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

        if any(phrase in lowered for phrase in ("thank you", "thank u", "thanks", "merci")):
            return AssistantReply(text="You're welcome! Is there anything else I can help you with?")

        if any(phrase in lowered for phrase in ("how are you", "ça va", "comment vas-tu")):
            return AssistantReply(text="I am doing great, thank you! How can I make your day easier?")

        if any(phrase in lowered for phrase in ("who are you", "what is your name", "qui es-tu")):
            return AssistantReply(
                text="I am Namana, your everyday voice friend. I can help you with reminders, nearby places and routes, weather, reading bills, and finding your saved objects."
            )

        if any(phrase in lowered for phrase in ("what time", "quelle heure")):
            now = datetime.now().strftime("%H:%M")
            return AssistantReply(text=f"It is currently {now}.")

        if any(phrase in lowered for phrase in ("what day", "what date", "quel jour")):
            today = datetime.now().strftime("%A, %B %d, %Y")
            return AssistantReply(text=f"Today is {today}.")

        if any(phrase in lowered for phrase in ("save object", "save an object", "save my object", "take a photo")):
            return AssistantReply(
                text="Opening the camera. Take a photo of your object.",
                action_result={"open_camera": True, "object_name": "saved object"},
            )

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
            llm_reply = chat_service.answer_general_question(cleaned)
            msg = llm_reply or (
                "I'm not sure what you'd like me to do. You can ask me to set a reminder, "
                "add to your shopping list, check the weather, find a nearby place, "
                "suggest a dinner recipe, or remember where you put an object."
            )
            self.storage.log_history(cleaned, "general_chat" if llm_reply else "unknown", msg, confirmed=True if llm_reply else False)
            return AssistantReply(text=msg)

        intent, args, summary = parsed

        # Instant real-time lookup for saved objects and recipes (no confirmation delay)
        if intent in {"find_saved_object", "suggest_recipe"}:
            result = self._execute_tool(intent, args)
            msg = result.get("message", "Done.")
            self.storage.log_history(cleaned, intent, msg, confirmed=True)
            return AssistantReply(text=msg, needs_confirmation=False, action_result=result)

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
        if intent == "get_current_location":
            return places_service.get_current_location(lat=self.user_lat, lon=self.user_lon)
        if intent == "find_place_by_name":
            return places_service.find_place_by_name(lat=self.user_lat, lon=self.user_lon, **args)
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
        if intent == "suggest_recipe":
            return recipe_service.suggest_recipe(**args)
        return {"status": "error", "message": f"Unknown tool: {intent}"}
