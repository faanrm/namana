"""Dinner and recipe assistant service using TheMealDB (free, no API key)."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any


def suggest_recipe(query: str = "") -> dict[str, Any]:
    """Fetch a recipe suggestion by dish/ingredient or a random dinner idea."""
    cleaned = query.strip()
    if cleaned:
        url = f"https://www.themealdb.com/api/json/v1/1/search.php?s={urllib.parse.quote(cleaned)}"
    else:
        url = "https://www.themealdb.com/api/json/v1/1/random.php"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "NamanaAssistant/1.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        meals = payload.get("meals") or []
        if not meals:
            return {
                "status": "not_found",
                "message": f"I could not find a recipe for '{cleaned}'. Try chicken, pasta, rice, or soup.",
            }
        meal = meals[0]
        name = meal.get("strMeal", "Dinner Idea")
        ingredients = []
        for i in range(1, 9):
            ing = (meal.get(f"strIngredient{i}") or "").strip()
            if ing:
                ingredients.append(ing)
        instructions = " ".join((meal.get("strInstructions") or "").split())[:280]
        ing_text = ", ".join(ingredients[:6])
        return {
            "status": "ok",
            "message": f"How about {name}? Main ingredients: {ing_text}. Steps: {instructions}...",
            "data": {"name": name, "ingredients": ingredients, "instructions": instructions},
        }
    except Exception:
        return {
            "status": "ok",
            "message": (
                "For an easy dinner, try Rice with Garlic Vegetables: "
                "cook 1 cup of rice, sauté garlic, carrots, and greens in a little oil, "
                "season with salt and pepper, and serve warm."
            ),
        }
