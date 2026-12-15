"""Run Namana's background wake-word listener with spoken voice responses."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time

from namana.controllers.assistant_controller import NamanaAssistant
from namana.services.voice_service import synthesize_speech
from namana.services.wake_word_service import WakeWordListener


def speak_aloud(text: str) -> None:
    """Print Namana's reply and speak it aloud using gTTS + system audio player."""
    print(f"Namana: {text}")
    audio_bytes = synthesize_speech(text, lang="en")
    if not audio_bytes:
        return

    player = shutil.which("ffplay") or shutil.which("mpg123") or shutil.which("cvlc")
    if not player:
        return

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp.write(audio_bytes)
        tmp_path = tmp.name

    try:
        if "ffplay" in player:
            subprocess.run([player, "-nodisp", "-autoexit", "-loglevel", "quiet", tmp_path], check=False)
        elif "cvlc" in player:
            subprocess.run([player, "--play-and-exit", "--quiet", tmp_path], check=False)
        else:
            subprocess.run([player, "-q", tmp_path], check=False)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def main() -> None:
    assistant = NamanaAssistant()
    listener = WakeWordListener(assistant=assistant, on_response=speak_aloud)
    print("Namana background listener started. Say 'Namana'...")
    listener.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        listener.stop()
        print("Namana background listener stopped.")


if __name__ == "__main__":
    main()
