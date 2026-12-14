"""Document & bill reading service for users who have difficulty reading."""

from __future__ import annotations

import io
import re
from typing import Any


def extract_text_from_image(image_bytes: bytes) -> str | None:
    """Extract text from a photographed bill or document using pytesseract if available."""
    try:
        import pytesseract  # type: ignore
        from PIL import Image  # type: ignore
    except ImportError:
        return None

    try:
        image = Image.open(io.BytesIO(image_bytes))
        text = pytesseract.image_to_string(image)
        return text.strip() or None
    except Exception:
        return None


def summarize_for_speech(raw_text: str) -> dict[str, Any]:
    """Format a message or bill into a clear, spoken-friendly summary."""
    cleaned = " ".join(raw_text.split())
    if not cleaned:
        return {
            "status": "empty",
            "message": "I could not find any readable text in that document.",
        }

    # Detect common bill/invoice fields (amount, due date)
    amount_match = re.search(
        r"(?:total|amount due|montant|à payer)\s*:?\s*([0-9]+(?:[.,][0-9]{1,2})?\s*(?:€|\$|ar|mga|eur|usd)?)",
        cleaned,
        flags=re.IGNORECASE,
    )
    date_match = re.search(
        r"(?:due date|échéance|avant le)\s*:?\s*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4})",
        cleaned,
        flags=re.IGNORECASE,
    )

    if amount_match or date_match:
        parts = ["Here is what I read on your bill."]
        if amount_match:
            parts.append(f"The total amount is {amount_match.group(1).strip()}.")
        if date_match:
            parts.append(f"The due date is {date_match.group(1).strip()}.")
        return {
            "status": "ok",
            "message": " ".join(parts),
            "raw_text": cleaned,
        }

    snippet = cleaned[:300] + ("..." if len(cleaned) > 300 else "")
    return {
        "status": "ok",
        "message": f"Here is what the message says: {snippet}",
        "raw_text": cleaned,
    }
