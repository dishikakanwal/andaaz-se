"""Step 3: the recipe card UI.

Run:  .venv/Scripts/streamlit.exe run app/streamlit_app.py
"""
import hashlib
import json
import os
import sys
import tempfile

import streamlit as st

sys.path.append(os.path.dirname(__file__))
import storage  # noqa: E402
import style  # noqa: E402
from recipe_agent import transcript_to_recipe  # noqa: E402
from transcribe import transcribe  # noqa: E402

st.set_page_config(page_title="Andaaz Se", page_icon="🍲", layout="centered")
st.markdown(style.CSS, unsafe_allow_html=True)
_stage = 4 if st.session_state.get("recipe") else 3 if st.session_state.get("transcript") else 1
st.markdown(style.hero(_stage), unsafe_allow_html=True)

CACHE_DIR = os.path.join("outputs", "transcripts")


def cached_transcribe(audio_bytes: bytes, suffix: str) -> dict:
    """Same file -> same transcript, even after a restart.

    Whisper is not fully repeatable, so we save each transcript to disk keyed by
    a hash of the audio. Keeps the demo stable and saves Groq quota.
    """
    key = hashlib.sha256(audio_bytes).hexdigest()[:16]
    cache_path = os.path.join(CACHE_DIR, f"{key}.json")
    if os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as f:
            return json.load(f)
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(audio_bytes)
        path = tmp.name
    try:
        data = transcribe(path, "hi")
    finally:
        os.remove(path)
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data


audio = st.file_uploader("1. Upload a cooking recording", type=["wav", "m4a", "mp3", "ogg", "webm"])

if audio is not None:
    st.audio(audio)
    suffix = os.path.splitext(audio.name)[1]
    if st.button("2. Listen to the cook"):
        with st.spinner("Transcribing..."):
            try:
                st.session_state["transcript"] = cached_transcribe(audio.getvalue(), suffix)
                st.session_state["audio_bytes"] = audio.getvalue()
                st.session_state["audio_ext"] = suffix
                st.session_state.pop("recipe", None)
            except Exception as e:  # noqa: BLE001
                st.error(f"Could not transcribe: {e}")

transcript = st.session_state.get("transcript")
if transcript:
    st.markdown("**3. Check what we heard.** Speech recognition makes mistakes. "
                "Fix any wrong words (e.g. a misheard ingredient) before making the recipe.")
    edited = st.text_area("Transcript", transcript["text"].strip(), height=180)
    notes = st.text_area(
        "Corrections or notes, in any language (Hinglish is fine)",
        placeholder="e.g.  kutawa darakh = kuta hua adrak\n       chammach matlab chhota chammach (teaspoon)",
        height=80,
    )
    if st.button("4. Make my recipe", type="primary"):
        with st.status("Understanding the recipe (Strands agent)...") as status:
            try:
                text = edited
                if notes.strip():
                    text += "\n\nCorrections from the user (these override the transcript):\n" + notes.strip()
                recipe = transcript_to_recipe({**transcript, "text": text})
                st.session_state["recipe"] = recipe.model_dump()
                if storage.enabled():
                    status.update(label="Saving to Amazon S3...")
                    key = hashlib.sha256(st.session_state["audio_bytes"]).hexdigest()[:16]
                    uri = storage.save(key, st.session_state["audio_bytes"], st.session_state["audio_ext"],
                                       transcript, st.session_state["recipe"])
                    st.session_state["saved_uri"] = uri
                status.update(label="Done", state="complete")
            except Exception as e:  # noqa: BLE001
                status.update(label="Failed", state="error")
                st.error(f"Something went wrong: {e}")

with st.sidebar:
    st.subheader("📚 Family recipe book")
    if storage.enabled():
        st.caption("Saved in Amazon S3")
        try:
            saved = storage.list_recipes()
        except Exception as e:  # noqa: BLE001
            saved = []
            st.error(f"Could not reach S3: {e}")
        for item in saved:
            if st.button(item["title"], key=item["key"]):
                st.session_state["recipe"] = item["recipe"]
                st.session_state.pop("audio_bytes", None)
        if not saved:
            st.caption("No recipes saved yet.")
    else:
        st.caption("Add S3_BUCKET to .env to save recipes to Amazon S3.")

recipe = st.session_state.get("recipe")
if recipe:
    if st.session_state.get("saved_uri"):
        st.success(f"Saved to Amazon S3: {st.session_state['saved_uri']}")
    serves = f'<div class="serves">Serves {style.e(recipe["serves"])}</div>' if recipe.get("serves") else ""
    st.markdown(f'<div class="recipe-title">{style.e(recipe["title"])}</div>{serves}', unsafe_allow_html=True)

    st.markdown('<div class="section-title">Ingredients</div>'
                '<div class="legend">exact = she said a clear amount · approximate = household measure · '
                'andaaz se = by feel, so start small</div>', unsafe_allow_html=True)
    for ing in recipe["ingredients"]:
        st.markdown(style.ingredient_card(ing), unsafe_allow_html=True)

    st.markdown('<div class="section-title">Steps</div>', unsafe_allow_html=True)
    for step in recipe["steps"]:
        st.markdown(style.step_card(step), unsafe_allow_html=True)
        if step.get("start_sec") is not None and st.session_state.get("audio_bytes"):
            if st.toggle("▶ Hear the cook say this", key=f"play_{step['number']}"):
                st.audio(st.session_state["audio_bytes"], start_time=int(step["start_sec"]))

    if recipe.get("questions_for_cook"):
        st.markdown('<div class="section-title">Questions to ask the cook</div>', unsafe_allow_html=True)
        for q in recipe["questions_for_cook"]:
            st.markdown(f'<div class="card question">❓ {style.e(q)}</div>', unsafe_allow_html=True)

    with st.expander("Behind the scenes"):
        if recipe.get("possible_mishearings"):
            st.write("Words the speech recogniser probably misheard:")
            st.json(recipe["possible_mishearings"])
        if st.session_state.get("transcript"):
            st.write("Machine transcript (before your edits):")
            st.write(st.session_state["transcript"]["text"])

    st.download_button("Download recipe (JSON)", json.dumps(recipe, ensure_ascii=False, indent=2),
                       file_name="recipe.json", mime="application/json")
