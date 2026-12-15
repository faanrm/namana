"""Intent parsing and safety-guard service for Namana."""

from __future__ import annotations

import json
import os
import re
from typing import Any

MEDICAL_PATTERNS = [
    r"\bdiagnos(e|is)\b",
    r"\bwhat disease\b",
    r"\bdo i have\b",
    r"\bsymptoms?\b",
    r"\bmedical advice\b",
    r"\bprescrib(e|ption)\b",
]

RESTRICTED_ACTION_PATTERNS = [
    r"\bsend (a )?(message|sms|text|email)\b",
    r"\btext (my |to )?\w+\b",
    r"\bpay\b",
    r"\bmake a payment\b",
    r"\btransfer money\b",
]


def check_safety_limits(lowered_text: str) -> tuple[str, str] | None:
    """Return (intent_label, refusal_message) if the request violates safety limits."""
    if any(re.search(pat, lowered_text) for pat in MEDICAL_PATTERNS):
        return (
            "safety_block_medical",
            "I cannot give medical diagnoses or medical advice. Please consult a doctor or healthcare professional.",
        )
    if any(re.search(pat, lowered_text) for pat in RESTRICTED_ACTION_PATTERNS):
        return (
            "safety_block_restricted",
            "For your safety, Namana does not send messages or make payments without explicit approval, and those actions are disabled in this demo.",
        )
    return None


def parse_intent(user_text: str) -> tuple[str, dict[str, Any], str] | None:
    """Parse user intent using OpenAI function calling if configured, else local rules."""
    return _parse_with_llm(user_text) or _parse_locally(user_text)


def _parse_with_llm(user_text: str) -> tuple[str, dict[str, Any], str] | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    try:
        from openai import OpenAI  # type: ignore
    except ImportError:
        return None

    tool_schemas = [
        {
            "type": "function",
            "function": {
                "name": "create_reminder",
                "description": "Create a reminder with text and optional time.",
                "parameters": {
                    "type": "object",
                    "properties": {"text": {"type": "string"}, "when": {"type": "string"}},
                    "required": ["text"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_note",
                "description": "Save a quick note.",
                "parameters": {
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "add_to_shopping_list",
                "description": "Add an item to the shopping list.",
                "parameters": {
                    "type": "object",
                    "properties": {"item": {"type": "string"}, "quantity": {"type": "string"}},
                    "required": ["item"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_weather_forecast",
                "description": "Get weather forecast for today, tomorrow, or weekend.",
                "parameters": {"type": "object", "properties": {"day": {"type": "string"}}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "find_nearby_places",
                "description": "Find nearby pharmacy, grocery, hospital, or bakery.",
                "parameters": {
                    "type": "object",
                    "properties": {"category": {"type": "string"}},
                    "required": ["category"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "save_object",
                "description": "Save where the user placed an object.",
                "parameters": {
                    "type": "object",
                    "properties": {"object_name": {"type": "string"}, "location": {"type": "string"}},
                    "required": ["object_name", "location"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "find_saved_object",
                "description": "Find where a saved object was placed.",
                "parameters": {
                    "type": "object",
                    "properties": {"object_name": {"type": "string"}},
                    "required": ["object_name"],
                },
            },
        },
    ]

    try:
        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model=os.getenv("NAMANA_LLM_MODEL", "gpt-4o-mini"),
            messages=[
                {
                    "role": "system",
                    "content": "You are Namana, an everyday voice assistant. Choose the single best tool for the user's request.",
                },
                {"role": "user", "content": user_text},
            ],
            tools=tool_schemas,
            tool_choice="auto",
            temperature=0,
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return None
        call = msg.tool_calls[0]
        intent = call.function.name
        args = json.loads(call.function.arguments or "{}")
        summary = f"{intent.replace('_', ' ')} ({', '.join(f'{k}={v}' for k, v in args.items())})"
        return intent, args, summary
    except Exception:
        return None


def _parse_locally(user_text: str) -> tuple[str, dict[str, Any], str] | None:
    lower = user_text.lower().strip()

    m = re.search(r"(?:i put|i left|save)\s+(?:my\s+)?(.+?)\s+(in|on|at|under|near)\s+(.+)", lower)
    if m:
        obj = m.group(1).strip()
        loc = f"{m.group(2)} {m.group(3)}".strip(" .")
        return "save_object", {"object_name": obj, "location": loc}, f"Save '{obj}' location as '{loc}'"

    m = re.search(r"(?:where (?:is|are)|find)\s+(?:my\s+)?(.+)", lower)
    if m and not any(w in lower for w in ("pharmacy", "grocery", "hospital", "bakery", "nearest", "nearby")):
        obj = m.group(1).strip(" ?.")
        return "find_saved_object", {"object_name": obj}, f"Search for your '{obj}'"

    m = re.search(r"remind me to\s+(.+)", lower)
    if m:
        rest = m.group(1).strip(" .")
        when = "unspecified"
        for time_kw in ("tomorrow", "today", "tonight", "at ", "next "):
            if time_kw in rest:
                idx = rest.find(time_kw)
                when = rest[idx:].strip()
                rest = rest[:idx].strip()
                break
        return "create_reminder", {"text": rest, "when": when}, f"Create reminder '{rest}' ({when})"

    m = re.search(r"(?:take a note|note that|write down)\s*:?\s*(.+)", lower)
    if m:
        note_text = m.group(1).strip(" .")
        return "create_note", {"text": note_text}, f"Save note '{note_text}'"

    if "shopping list" in lower and any(w in lower for w in ("show", "what", "read", "list")):
        return "get_shopping_list", {}, "Read your shopping list"

    m = re.search(r"remove\s+(.+?)\s+from\s+(?:my\s+)?shopping list", lower)
    if m:
        item = m.group(1).strip(" .")
        return "remove_from_shopping_list", {"item": item}, f"Remove '{item}' from your shopping list"

    m = re.search(r"(?:add|buy|need)\s+(.+?)(?:\s+to\s+(?:my\s+)?shopping list)?$", lower)
    if m and ("shopping list" in lower or lower.startswith("buy ") or lower.startswith("add ")):
        item = m.group(1).strip(" .")
        return "add_to_shopping_list", {"item": item, "quantity": "1"}, f"Add '{item}' to your shopping list"

    if any(w in lower for w in ("briefing", "status report", "daily summary", "what's my day")):
        return "get_daily_briefing", {}, "Give your daily briefing"

    # Medication reminders: "remind me to take aspirin at 8am" / "medication paracetamol every morning"
    m = re.search(r"(?:take|medication|medicine|pill)\s+([a-zA-Z0-9\s-]+?)(?:\s+(at|every|in the)\s+(.+))?$", lower)
    if m and any(w in lower for w in ("medication", "medicine", "pill", "take ")):
        med = m.group(1).strip(" .")
        sched = f"{m.group(2)} {m.group(3)}".strip(" .") if m.group(2) else "daily"
        return "add_medication_reminder", {"medicine": med, "schedule": sched}, f"Save medication reminder '{med}' ({sched})"

    # Daily check-in: "i am okay" / "check in" / "daily check-in"
    if any(w in lower for w in ("check in", "check-in", "i am okay", "i'm okay", "doing well")):
        return "record_daily_checkin", {"status": "ok"}, "Record your daily check-in"

    # Emergency contact: "set emergency contact Marie 0341234567"
    m = re.search(r"emergency contact\s+([a-zA-Z]+)\s+([0-9+\s-]+)", lower)
    if m:
        name = m.group(1).strip().title()
        phone = m.group(2).strip()
        return "set_emergency_contact", {"name": name, "phone": phone}, f"Set emergency contact {name} ({phone})"

    # Read message aloud: "read this message: ..."
    m = re.search(r"read (?:this )?(?:message|bill|invoice)\s*:?\s*(.+)", lower)
    if m:
        raw = m.group(1).strip()
        return "read_document_aloud", {"raw_text": raw}, "Read this message or bill aloud"

    if any(w in lower for w in ("weather", "forecast", "rain", "temperature")):
        day = "tomorrow" if "tomorrow" in lower else ("weekend" if "weekend" in lower else "today")
        return "get_weather_forecast", {"day": day}, f"Check weather forecast for {day}"

    # Dinner / recipe: "help me prepare dinner" / "recipe for chicken" / "what can i cook"
    if any(w in lower for w in ("recipe", "recette", "prepare dinner", "cook", "cuisiner", "dîner")):
        m = re.search(r"(?:recipe for|recette (?:de|pour)|cook)\s+([a-zA-Z\s]+)", lower)
        dish = m.group(1).strip(" ?.") if m and m.group(1).strip() not in ("dinner", "for dinner") else ""
        return "suggest_recipe", {"query": dish}, f"Suggest a recipe{f' for {dish}' if dish else ''}"

    # Current location: "where am i"
    if any(p in lower for p in ("where am i", "my location", "my position", "où suis-je", "ma position")):
        return "get_current_location", {}, "Find your current address"

    # Itinerary / destination: "i want to go to Analakely" / "route to ..." / "take me to ..."
    m = re.search(r"(?:i want to go to|go to|take me to|route to|directions to|itin[eé]raire (?:vers|pour))\s+(.+)", lower)
    if m:
        dest = m.group(1).strip(" ?.")
        return "find_place_by_name", {"destination": dest}, f"Find route to '{dest}'"

    if any(w in lower for w in ("nearest", "nearby", "pharmacy", "grocery", "hospital", "bakery", "supermarket", "restaurant", "food", "eat", "hungry")):
        if any(w in lower for w in ("restaurant", "food", "eat", "hungry")):
            return "find_nearby_places", {"category": "restaurant"}, "Find nearby restaurants or food"
        for cat in ("pharmacy", "grocery", "supermarket", "hospital", "bakery"):
            if cat in lower:
                return "find_nearby_places", {"category": cat}, f"Find nearby {cat}"
        return "find_nearby_places", {"category": "pharmacy"}, "Find nearby places"

    return None
