"""General conversational AI service (supports Groq, Ollama, OpenRouter, or OpenAI)."""

from __future__ import annotations

import os


def answer_general_question(user_text: str) -> str | None:
    """Answer any general question naturally like a human assistant when an LLM is configured."""
    api_key = os.getenv("NAMANA_LLM_API_KEY") or os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("NAMANA_LLM_BASE_URL") or None
    model = os.getenv("NAMANA_LLM_MODEL", "gpt-4o-mini")


    if not api_key and base_url:
        api_key = "ollama"
    if not api_key:
        return None

    try:
        from openai import OpenAI  # type: ignore

        client = OpenAI(api_key=api_key, base_url=base_url)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Namana (meaning 'friend' in Malagasy), a warm, knowledgeable, human-like everyday voice assistant "
                        "built for everyone: elderly people, people with disabilities, students doing homework, and people doing research. "
                        "Give clear, helpful, well-structured answers in the same language the user used (English, French, or Malagasy). "
                        "For homework or research, explain step by step in simple words. "
                        "Keep responses natural for voice reading. Never give medical diagnoses or make unapproved payments."
                    ),
                },
                {"role": "user", "content": user_text},
            ],
            temperature=0.6,
            max_tokens=400,
        )
        content = resp.choices[0].message.content
        return content.strip() if content else None
    except Exception:
        return None
