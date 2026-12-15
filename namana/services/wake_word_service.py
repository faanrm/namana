"""Background wake-word listener service for Namana (using sounddevice)."""

from __future__ import annotations

import io
import os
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
            import numpy as np  # type: ignore
            import sounddevice as sd  # type: ignore
            from scipy.io.wavfile import write as wav_write  # type: ignore
        except ImportError as exc:
            self.on_response(f"Missing audio dependency: {exc}")
            return

        sample_rate = 16000
        chunk_seconds = 4
        self.on_response("Listening...")

        while not self._stop_event.is_set():
            try:
                recording = sd.rec(
                    int(chunk_seconds * sample_rate),
                    samplerate=sample_rate,
                    channels=1,
                    dtype="int16",
                )
                sd.wait()

                # Skip silent chunks
                if np.abs(recording).mean() < 5:
                    continue

                buf = io.BytesIO()
                wav_write(buf, sample_rate, recording)
                lang = os.getenv("NAMANA_LANG", "en-US")
                text = transcribe_audio_bytes(buf.getvalue(), language=lang)
                if not text:
                    continue

                print(f"Heard: {text}")
                lowered = text.lower()
                wake_aliases = ("namana", "naman", "namane", "nominal", "nomana", "na mana", "nanana")
                is_wake = any(alias in lowered for alias in wake_aliases)
                is_awake = time.time() < self._awake_until or self.assistant.pending_action is not None

                if is_wake or is_awake:
                    normalized = text
                    for alias in wake_aliases:
                        if alias in lowered and alias != "namana":
                            normalized = lowered.replace(alias, "namana")
                            break
                    reply = self.assistant.handle_message(normalized)
                    self._awake_until = time.time() + 60.0
                    self.on_response(reply.text)
            except Exception as exc:
                print(f"[Listener error] {exc}")
                continue
