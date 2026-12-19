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
from recipe_agent import transcript_to_recipe  # noqa: E402
from transcribe import transcribe  # noqa: E402

st.set_page_config(page_title="Andaaz Se", page_icon="🍲", layout="centered")
st.title("🍲 Andaaz Se")
st.caption("Record the cook talking while they cook. Get a recipe a beginner can follow, "
           "with every 'andaaz se' amount kept honest.")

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


PRECISION_BADGE = {
    "exact": "🟢 exact",
    "approximate": "🟡 approximate",
    "andaaz": "🟠 andaaz se",
}

audio = st.file_uploader("1. Upload a cooking recording", type=["wav", "m4a", "mp3", "ogg", "webm"])

if audio is not None:
    st.audio(audio)
    suffix = os.path.splitext(audio.name)[1]
    if st.button("2. Listen to the cook"):
        with st.spinner("Transcribing..."):
            try:
                st.session_state["transcript"] = cached_transcribe(audio.getvalue(), suffix)
                st.session_state["audio_bytes"] = audio.getvalue()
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
                status.update(label="Done", state="complete")
            except Exception as e:  # noqa: BLE001
                status.update(label="Failed", state="error")
                st.error(f"Something went wrong: {e}")

recipe = st.session_state.get("recipe")
if recipe:
    st.header(recipe["title"])
    if recipe.get("serves"):
        st.write(f"Serves: {recipe['serves']}")

    st.subheader("Ingredients")
    for ing in recipe["ingredients"]:
        amount = " ".join(x for x in [ing.get("amount"), ing.get("unit")] if x) or "—"
        line = f"**{ing['name']}**: {amount}  ·  {PRECISION_BADGE.get(ing['precision'], ing['precision'])}"
        if ing.get("needs_confirmation"):
            line += "  ·  ⚠️ check with the cook"
        st.markdown(line)
        detail = f"_She said:_ “{ing['raw_phrase']}”"
        if ing.get("beginner_estimate"):
            detail += f"  ·  _Beginner start:_ {ing['beginner_estimate']}"
        st.caption(detail)

    st.subheader("Steps")
    for step in recipe["steps"]:
        st.markdown(f"**{step['number']}.** {step['instruction']}")
        if step.get("sensory_cue"):
            st.markdown(f"&nbsp;&nbsp;&nbsp;👀 _The cook's cue:_ {step['sensory_cue']}")
        if step.get("beginner_tip"):
            st.markdown(f"&nbsp;&nbsp;&nbsp;💡 _AI tip (not from the cook):_ {step['beginner_tip']}")
        ts = f"{step['start_sec']:.0f}s" if step.get("start_sec") is not None else ""
        st.caption(f"{ts} · “{step['raw_quote']}”")
        if step.get("start_sec") is not None and st.session_state.get("audio_bytes"):
            if st.toggle("▶ Hear the cook say this", key=f"play_{step['number']}"):
                st.audio(st.session_state["audio_bytes"], start_time=int(step["start_sec"]))

    if recipe.get("questions_for_cook"):
        st.subheader("Questions to ask the cook")
        for q in recipe["questions_for_cook"]:
            st.markdown(f"- {q}")

    with st.expander("Behind the scenes"):
        if recipe.get("possible_mishearings"):
            st.write("Words the speech recogniser probably misheard:")
            st.json(recipe["possible_mishearings"])
        st.write("Machine transcript (before your edits):")
        st.write(st.session_state["transcript"]["text"])

    st.download_button("Download recipe (JSON)", json.dumps(recipe, ensure_ascii=False, indent=2),
                       file_name="recipe.json", mime="application/json")
