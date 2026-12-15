"""FastAPI HTTP controller for Namana."""

from __future__ import annotations

from pathlib import Path
import uuid

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from namana.controllers.assistant_controller import NamanaAssistant
from namana.services.storage_factory import get_storage
from namana.services.voice_service import synthesize_speech, transcribe_audio_bytes

UPLOAD_DIR = Path("data/uploads/objects")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Namana API", version="0.1.0")
app.mount("/css", StaticFiles(directory="mobile/www/css"), name="css")
app.mount("/js", StaticFiles(directory="mobile/www/js"), name="js")
app.mount("/uploads", StaticFiles(directory="data/uploads"), name="uploads")
storage = get_storage()
assistant = NamanaAssistant(storage=storage)


class ChatRequest(BaseModel):
    text: str
    lat: float | None = None
    lon: float | None = None


class ConfirmRequest(BaseModel):
    approved: bool


class TtsRequest(BaseModel):
    text: str
    lang: str = "en"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return Path("mobile/www/index.html").read_text(encoding="utf-8")


@app.get("/manifest.json")
def manifest():
    import json

    return JSONResponse(json.loads(Path("mobile/www/manifest.json").read_text(encoding="utf-8")))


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


@app.post("/tts")
def tts(req: TtsRequest) -> Response:
    lang_code = req.lang.split("-")[0].lower() if req.lang else "en"
    audio = synthesize_speech(req.text, lang=lang_code)
    if not audio:
        return Response(status_code=204)
    return Response(content=audio, media_type="audio/mpeg")


@app.post("/objects/photo")
async def save_object_photo(
    object_name: str = Form(...),
    location: str = Form(...),
    file: UploadFile = File(...),
) -> dict:
    ext = Path(file.filename or "photo.jpg").suffix or ".jpg"
    filename = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOAD_DIR / filename
    dest.write_bytes(await file.read())
    image_url = f"/uploads/objects/{filename}"
    record = storage.save_object_location(object_name=object_name, location=location, image_url=image_url)
    return {"status": "ok", "data": record}
