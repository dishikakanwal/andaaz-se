"""Web server for the Andaaz Se UI.

Run from the project folder:
    .venv/Scripts/python.exe -m uvicorn server:app --app-dir app --port 8000
Then open http://localhost:8000
"""
import hashlib
import json
import os
import re

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import storage
from recipe_agent import build_recipe
from transcribe import transcribe

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "outputs")
AUDIO_DIR = os.path.join(OUT, "audio")
TRANSCRIPT_DIR = os.path.join(OUT, "transcripts")
RECIPE_DIR = os.path.join(OUT, "recipes")
SAMPLE = os.path.join(ROOT, "samples", "chai.wav")
ALLOWED = {".wav", ".m4a", ".mp3", ".ogg", ".webm", ".mp4", ".flac"}

for d in (AUDIO_DIR, TRANSCRIPT_DIR, RECIPE_DIR):
    os.makedirs(d, exist_ok=True)

app = FastAPI(title="Andaaz Se")


def _check(rec_id: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{16}", rec_id):
        raise HTTPException(400, "Bad recording id")
    return rec_id


def _audio_path(rec_id: str) -> str:
    _check(rec_id)
    for name in os.listdir(AUDIO_DIR):
        if name.startswith(rec_id + "."):
            return os.path.join(AUDIO_DIR, name)
    raise HTTPException(404, "Recording not found")


def _transcribe_cached(rec_id: str) -> dict:
    """Whisper isn't fully repeatable, so each recording is transcribed once and saved."""
    path = os.path.join(TRANSCRIPT_DIR, f"{rec_id}.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    data = transcribe(_audio_path(rec_id), "hi")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data


def _store_audio(data: bytes, ext: str) -> str:
    rec_id = hashlib.sha256(data).hexdigest()[:16]
    path = os.path.join(AUDIO_DIR, rec_id + ext)
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(data)
    return rec_id


def _transcript_response(rec_id: str) -> dict:
    t = _transcribe_cached(rec_id)
    return {"id": rec_id, "text": t["text"].strip(), "language": t.get("language"),
            "duration": t.get("duration")}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED:
        raise HTTPException(400, f"Please upload one of: {', '.join(sorted(ALLOWED))}")
    data = await file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(400, "File is over 25 MB. Record in m4a/mp3, or split it.")
    return {"id": _store_audio(data, ext)}


@app.post("/api/sample")
def sample():
    if not os.path.exists(SAMPLE):
        raise HTTPException(404, "samples/chai.wav not found")
    with open(SAMPLE, "rb") as f:
        return {"id": _store_audio(f.read(), ".wav")}


@app.post("/api/transcribe/{rec_id}")
def transcribe_endpoint(rec_id: str):
    try:
        return _transcript_response(rec_id)
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Transcription failed: {e}") from e


class RecipeRequest(BaseModel):
    id: str
    text: str
    notes: str = ""


@app.post("/api/recipe")
def recipe_endpoint(req: RecipeRequest):
    _check(req.id)
    transcript = _transcribe_cached(req.id)
    text = req.text
    if req.notes.strip():
        text += "\n\nCorrections from the user (these override the transcript):\n" + req.notes.strip()
    try:
        recipe = build_recipe({**transcript, "text": text, "original_text": transcript["text"]})
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"The recipe agent failed: {e}") from e
    recipe["id"] = req.id
    if storage.enabled():
        # Keep the family recipe book in Amazon S3: audio + transcript + recipe
        try:
            audio_path = _audio_path(req.id)
            with open(audio_path, "rb") as f:
                audio_bytes = f.read()
            recipe["saved_to"] = storage.save(req.id, audio_bytes, os.path.splitext(audio_path)[1],
                                              transcript, recipe)
        except Exception as e:  # noqa: BLE001
            recipe["save_error"] = f"Could not save to S3: {e}"
    with open(os.path.join(RECIPE_DIR, f"{req.id}.json"), "w", encoding="utf-8") as f:
        json.dump(recipe, f, ensure_ascii=False, indent=2)
    return recipe


@app.get("/api/storage")
def storage_status():
    return {"s3": storage.enabled(), "bucket": storage.BUCKET if storage.enabled() else None}


@app.get("/api/recipes")
def list_recipes():
    items = []
    for name in os.listdir(RECIPE_DIR):
        if name.endswith(".json"):
            path = os.path.join(RECIPE_DIR, name)
            with open(path, encoding="utf-8") as f:
                r = json.load(f)
            items.append({"id": name[:-5], "title": r.get("title", "Recipe"), "mtime": os.path.getmtime(path)})
    return sorted(items, key=lambda x: x["mtime"], reverse=True)


@app.get("/api/recipes/{rec_id}")
def get_recipe(rec_id: str):
    _check(rec_id)
    path = os.path.join(RECIPE_DIR, f"{rec_id}.json")
    if not os.path.exists(path):
        raise HTTPException(404, "Recipe not found")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/audio/{rec_id}")
def audio(rec_id: str):
    return FileResponse(_audio_path(rec_id))


app.mount("/", StaticFiles(directory=os.path.join(HERE, "static"), html=True), name="static")
