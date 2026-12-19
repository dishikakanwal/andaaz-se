"""Step 1: turn a cooking recording into text with timestamps.

Run:  .venv/Scripts/python.exe app/transcribe.py samples/chai.wav [hi]
"""
import json
import os
import sys

from dotenv import load_dotenv
from groq import Groq


def transcribe(audio_path: str, language: str | None = None) -> dict:
    """Send audio to Groq Whisper and return the result as a plain dict.

    The dict has: text (full transcript), language, duration, and
    segments (chunks with start/end seconds, used later for replay).
    """
    load_dotenv()  # reads GROQ_API_KEY from .env
    client = Groq()
    extra = {"language": language} if language else {}
    with open(audio_path, "rb") as f:
        result = client.audio.transcriptions.create(
            file=(os.path.basename(audio_path), f.read()),
            model="whisper-large-v3",
            response_format="verbose_json",
            temperature=0,  # most repeatable output
            **extra,
        )
    return result.model_dump()


def save_transcript(data: dict, path: str = "outputs/transcript.json") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        # ensure_ascii=False keeps Hindi readable instead of \u0915 codes
        json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    audio = sys.argv[1]
    lang = sys.argv[2] if len(sys.argv) > 2 else "hi"  # "hi" read better in tests; pass "auto" to let Whisper guess
    if lang == "auto":
        lang = None
    data = transcribe(audio, lang)
    print("Language:", data.get("language"))
    print("Duration:", data.get("duration"), "seconds")
    print("Text:", data["text"])
    for seg in data.get("segments", [])[:5]:
        print(f"  [{seg['start']:.1f}s - {seg['end']:.1f}s] {seg['text']}")
    save_transcript(data)
    print("Saved to outputs/transcript.json")
