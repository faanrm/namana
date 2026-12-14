"""Speech-to-Text (STT) and Text-to-Speech (TTS) service for Namana."""

from __future__ import annotations

import io
import os
import tempfile

_WHISPER_MODEL = None


def _get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is not None:
        return _WHISPER_MODEL
    try:
        from faster_whisper import WhisperModel  # type: ignore

        model_size = os.getenv("NAMANA_WHISPER_MODEL", "tiny")
        _WHISPER_MODEL = WhisperModel(model_size, device="cpu", compute_type="int8")
        return _WHISPER_MODEL
    except Exception:
        return None


def transcribe_audio_bytes(audio_bytes: bytes, language: str = "en-US") -> str | None:
    """Transcribe audio bytes offline using faster-whisper, with SpeechRecognition fallback."""
    whisper = _get_whisper_model()
    if whisper is not None:
        lang_code = language.split("-")[0].lower() if language else None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as tmp:
                tmp.write(audio_bytes)
                tmp.flush()
                segments, _ = whisper.transcribe(tmp.name, language=lang_code)
                text = " ".join(seg.text.strip() for seg in segments).strip()
                if text:
                    return text
        except Exception:
            pass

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
