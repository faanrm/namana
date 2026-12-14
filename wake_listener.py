"""Run Namana's background wake-word listener."""

from __future__ import annotations

import time

from namana.controllers.assistant_controller import NamanaAssistant
from namana.services.wake_word_service import WakeWordListener


def main() -> None:
    assistant = NamanaAssistant()
    listener = WakeWordListener(assistant=assistant)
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
