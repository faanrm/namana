"""Background wake-word listener service for Namana."""

from __future__ import annotations

import threading
import time
from typing import Callable

from namana.controllers.assistant_controller import NamanaAssistant
from namana.services.voice_service import transcribe_audio_bytes


class WakeWordListener:
    """Listens in the background for the wake word 'Namana' and responds."""

    def __init__(
        self,
        assistant: NamanaAssistant,
        on_response: Callable[[str], None] | None = None,
    ) -> None:
        self.assistant = assistant
        self.on_response = on_response or (lambda msg: print(f"Namana: {msg}"))
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._awake_until: float = 0.0

    def start(self) -> None:
        """Start the background microphone listener thread."""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._listen_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the background listener."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _listen_loop(self) -> None:
        try:
            import speech_recognition as sr  # type: ignore
        except ImportError:
            self.on_response("SpeechRecognition is not installed; background listener stopped.")
            return

        recognizer = sr.Recognizer()
        try:
            mic = sr.Microphone()
        except Exception as exc:
            self.on_response(f"No microphone available for background listener: {exc}")
            return

        with mic as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            while not self._stop_event.is_set():
                try:
                    audio = recognizer.listen(source, timeout=3, phrase_time_limit=5)
                    text = transcribe_audio_bytes(audio.get_wav_data())
                    if text:
                        print(f"Heard: {text}")
                    lowered = text.lower() if text else ""
                    wake_aliases = ("namana", "nominal", "nomana", "na mana", "nanana")
                    is_wake = any(alias in lowered for alias in wake_aliases)
                    is_awake = time.time() < self._awake_until or self.assistant.pending_action is not None

                    if is_wake or is_awake:
                        normalized = text
                        for alias in wake_aliases:
                            if alias in lowered and alias != "namana":
                                normalized = lowered.replace(alias, "namana")
                                break
                        reply = self.assistant.handle_message(normalized)
                        self._awake_until = time.time() + 20.0
                        self.on_response(reply.text)
                except Exception:
                    continue
