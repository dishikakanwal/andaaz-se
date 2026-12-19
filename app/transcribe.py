"""Step 1: turn a cooking recording into text with timestamps.

Run:  python app/transcribe.py samples/chai.m4a
"""
import json
import sys

from dotenv import load_dotenv
from groq import Groq


def transcribe(audio_path: str) -> dict:
    load_dotenv()  # reads GROQ_API_KEY from .env
    client = Groq()
    with open(audio_path, "rb") as f:
        result = client.audio.transcriptions.create(
            file=(audio_path, f.read()),
            model="whisper-large-v3",
            response_format="verbose_json",
            # TODO(you): try language="hi" and compare with no language set.
        )
    # TODO(you): turn `result` into a plain dict and return it.
    # Hint: print(type(result)) and look for a method that converts it.
    raise NotImplementedError


if __name__ == "__main__":
    data = transcribe(sys.argv[1])
    # TODO(you): print the full text, then save `data` to outputs/transcript.json
    # Question to answer: are the timestamps per sentence or per word?
