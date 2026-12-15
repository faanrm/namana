"""Speech-to-Text (STT) and Text-to-Speech (TTS) service for Namana."""

from __future__ import annotations

import io


def transcribe_audio_bytes(audio_bytes: bytes, language: str = "en-US") -> str | None:
    """Transcribe WAV audio bytes using SpeechRecognition (free Google Web Speech)."""
    try:
        import speech_recognition as sr  # type: ignore
    except ImportError:
        return None

    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio_data = recognizer.record(source)
        return recognizer.recognize_google(audio_data, language=language)
    except Exception:
        return None


def synthesize_speech(text: str, lang: str = "en") -> bytes | None:
    """Convert text to MP3 bytes using gTTS if available."""
    if not text.strip():
        return None
    try:
        from gtts import gTTS  # type: ignore
    except ImportError:
        return None

    try:
        buf = io.BytesIO()
        tts = gTTS(text=text, lang=lang)
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except Exception:
        return None
