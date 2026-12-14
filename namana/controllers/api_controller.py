"""FastAPI HTTP controller for Namana."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from namana.controllers.assistant_controller import NamanaAssistant
from namana.services.storage_factory import get_storage
from namana.services.voice_service import transcribe_audio_bytes

app = FastAPI(title="Namana API", version="0.1.0")
storage = get_storage()
assistant = NamanaAssistant(storage=storage)


class ChatRequest(BaseModel):
    text: str
    lat: float | None = None
    lon: float | None = None


class ConfirmRequest(BaseModel):
    approved: bool


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return Path("static/index.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatRequest) -> dict:
    reply = assistant.handle_message(req.text, lat=req.lat, lon=req.lon)
    return {
        "text": reply.text,
        "needs_confirmation": reply.needs_confirmation,
        "pending_summary": reply.pending_summary,
        "action_result": reply.action_result,
    }


@app.post("/confirm")
def confirm(req: ConfirmRequest) -> dict:
    reply = assistant.confirm_pending_action(approved=req.approved)
    return {
        "text": reply.text,
        "needs_confirmation": reply.needs_confirmation,
        "action_result": reply.action_result,
    }


@app.get("/state")
def get_state() -> dict:
    return storage.get_state()


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...), language: str = Form("en-US")) -> dict:
    audio_bytes = await file.read()
    text = transcribe_audio_bytes(audio_bytes, language=language)
    return {"text": text}
