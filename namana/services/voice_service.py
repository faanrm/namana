"""Speech-to-Text (STT) and Text-to-Speech (TTS) service for Namana."""

from __future__ import annotations

import asyncio
import io
import os
import shutil
import subprocess


def _to_wav_bytes(audio_bytes: bytes) -> bytes:
    """Convert non-WAV audio (e.g. browser webm/ogg) to 16kHz mono WAV using ffmpeg if available."""
    if audio_bytes[:4] == b"RIFF":
        return audio_bytes
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return audio_bytes
    try:
        proc = subprocess.run(
            [ffmpeg, "-i", "pipe:0", "-ar", "16000", "-ac", "1", "-f", "wav", "pipe:1"],
            input=audio_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        return proc.stdout
    except Exception:
        return audio_bytes


def transcribe_audio_bytes(audio_bytes: bytes, language: str = "en-US") -> str | None:
    """Transcribe audio bytes using SpeechRecognition (free Google Web Speech)."""
    try:
        import speech_recognition as sr  # type: ignore
    except ImportError:
        return None

    wav_bytes = _to_wav_bytes(audio_bytes)
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            audio_data = recognizer.record(source)
        return recognizer.recognize_google(audio_data, language=language)
    except Exception:
        return None


DEFAULT_VOICES = {
    "en": "en-GB-RyanNeural",
    "fr": "fr-FR-HenriNeural",
}


async def _edge_tts_bytes(text: str, voice: str) -> bytes:
    import edge_tts  # type: ignore

    communicate = edge_tts.Communicate(text, voice)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


def synthesize_speech(text: str, lang: str = "en", voice: str | None = None) -> bytes | None:
    """Convert text to MP3 bytes using edge-tts (neural voices), with gTTS fallback."""
    if not text.strip():
        return None

    lang_key = lang.split("-")[0].lower() if lang else "en"
    selected_voice = voice or os.getenv("NAMANA_TTS_VOICE") or DEFAULT_VOICES.get(lang_key, "en-GB-RyanNeural")

    try:
        return asyncio.run(_edge_tts_bytes(text, selected_voice))
    except Exception:
        pass

    try:
        from gtts import gTTS  # type: ignore

        buf = io.BytesIO()
        tts = gTTS(text=text, lang=lang_key)
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except Exception:
        return None
