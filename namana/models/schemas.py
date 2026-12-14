"""Core data models for Namana."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class PendingAction:
    """Represents an action waiting for explicit user confirmation."""

    intent: str
    args: dict[str, Any]
    summary: str
    raw_input: str


@dataclass
class AssistantReply:
    """Structured response from NamanaAssistant."""

    text: str
    needs_confirmation: bool = False
    pending_summary: str | None = None
    action_result: dict[str, Any] | None = None
