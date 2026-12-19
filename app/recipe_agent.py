"""Step 2: a Strands Agent turns the transcript into a structured recipe.

Strands Agents is AWS's open-source agent framework (counts as "Built on AWS").
We point it at Groq's OpenAI-compatible endpoint so it is free to run.

Run (after transcribe.py):  .venv/Scripts/python.exe app/recipe_agent.py
"""
import json
import os
from typing import Literal, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from strands import Agent
from strands.models.openai import OpenAIModel

from agent_tools import agent_steps, honesty_check, make_tools

# ---------------------------------------------------------------------------
# SCHEMA: the heart of the project. Draft by Claude; YOU must review and own
# every field. An interviewer will ask why each one exists.
# ---------------------------------------------------------------------------


class Ingredient(BaseModel):
    name: str = Field(description="Ingredient in simple English, e.g. 'ginger'")
    raw_phrase: str = Field(description="Exactly what the cook said, in the original language")
    amount: Optional[str] = Field(None, description="Amount if the cook gave or clearly implied one, e.g. '1/2', 'a pinch'")
    unit: Optional[str] = Field(None, description="Unit, e.g. 'cup', 'tbsp', 'pods'")
    precision: Literal["exact", "approximate", "andaaz"] = Field(
        description="exact = cook gave a number; approximate = rough but usable; andaaz = vague like 'thoda sa'"
    )
    beginner_estimate: Optional[str] = Field(
        None, description="Only for andaaz/approximate: a safe starting guess for a beginner, e.g. 'about 1 inch piece'"
    )
    needs_confirmation: bool = Field(description="True if a beginner should check this with the cook")


class Step(BaseModel):
    number: int
    instruction: str = Field(description="Short, clear instruction in simple English")
    sensory_cue: Optional[str] = Field(
        None, description="A see/smell/hear/feel cue the COOK actually said. Empty if she said none."
    )
    beginner_tip: Optional[str] = Field(
        None, description="Your own suggested cue or tip for a beginner, only when the cook gave none"
    )
    start_sec: Optional[float] = Field(None, description="Timestamp (seconds) where the cook said this")
    raw_quote: str = Field(description="The cook's original words for this step")


class Recipe(BaseModel):
    title: str
    serves: Optional[str] = None
    ingredients: list[Ingredient]
    steps: list[Step]
    questions_for_cook: list[str] = Field(description="Things the audio left unclear, to ask the cook")
    # Kept loose on purpose: the model invents its own keys here (e.g. heard /
    # corrected), and a strict shape made Groq reject the whole recipe.
    possible_mishearings: list[dict[str, str]] = Field(
        default_factory=list,
        description='Transcript words that look wrong, e.g. {"heard": "अद्रग", "likely_meant": "अदरक"}',
    )


# ---------------------------------------------------------------------------
# PROMPT RULES: also yours to own. These encode the "hard part".
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """You turn a home cook's spoken Hindi/Hinglish cooking commentary into a recipe a beginner can follow.

Rules:
1. Never invent a quantity the cook did not say or clearly imply. If unsure, leave amount empty and set needs_confirmation=true.
2. Always keep the cook's original words in raw_phrase / raw_quote.
3. Vague amounts ("thoda sa", "andaaz se", "ek mutthi") are precision="andaaz". Give a cautious beginner_estimate and set needs_confirmation=true.
4. Keep every sensory cue (colour, smell, sound, texture, boiling) as sensory_cue on its step.
5. Keep steps in the order the cook did them. Use the segment timestamps for start_sec.
6. The transcript comes from speech recognition and contains errors. If a word looks misheard, use the most likely meaning from context and list it in possible_mishearings.
7. Put anything unclear into questions_for_cook, phrased politely as a question to the cook. Only ask about things a beginner actually needs.
8. Household measures are NOT exact: "chammach/चम्मच" (could be a teaspoon or a tablespoon), "katori", "glass", "mutthi", "chutki" are precision="approximate" with a beginner_estimate in standard units.
9. sensory_cue is ONLY for a see/smell/hear/feel cue the cook actually said (e.g. "jab tak khushboo aaye"). Never invent one there. If a beginner would need a cue the cook did not give, put your suggestion in beginner_tip instead, so the user can tell the cook's knowledge from yours.
10. Keep the cook's verb meaning exactly: "कूटना" means crush/pound, not grate or chop.
11. Speech recognition sometimes inserts phrases nobody said (e.g. "subscribe", "thanks for watching"). Ignore them.
12. Read the WHOLE transcript before deciding an amount: if the cook repeats or confirms a number elsewhere (e.g. "do daane ... only two"), use it.
13. Keep separate actions as separate steps, in the cook's order. Do not merge "boil water and tea" with "add ginger when boiling".

Tools (use them before you write the recipe):
14. Call household_measures ONCE with every household or vague measure the cook used (chammach, katori, mutthi, chutki, thoda sa, inch...). Base beginner_estimate on its answers, not on your own guess.
15. Call find_in_recording ONCE with the cook's original words for every step. Use the returned start_sec. If a phrase is not found, re-check that step: do not keep a step the cook never said.
"""


def build_agent(tools: list | None = None) -> Agent:
    load_dotenv()
    model = OpenAIModel(
        client_args={
            "api_key": os.environ["GROQ_API_KEY"],
            "base_url": "https://api.groq.com/openai/v1",
        },
        # Override in .env with GROQ_MODEL=... if Groq changes its model list
        model_id=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        params={"temperature": 0.2, "max_tokens": 4000},
    )
    return Agent(model=model, system_prompt=SYSTEM_PROMPT, tools=tools or [], callback_handler=None)


def format_transcript(transcript: dict) -> str:
    """Give the model timestamped segments so it can fill start_sec."""
    lines = [f"[{s['start']:.1f}s] {s['text'].strip()}" for s in transcript.get("segments", [])]
    return "\n".join(lines) or transcript["text"]


def _run_agent(transcript: dict):
    """Run the Strands agent (with its tools). Returns (Recipe, agent)."""
    prompt = (
        "Full transcript (may have been corrected by the user; trust it over the timestamped version):\n"
        + transcript["text"].strip()
        + "\n\nOriginal machine transcript with timestamps (use only for start_sec):\n"
        + format_transcript(transcript)
    )
    segments = transcript.get("segments", [])
    # The model sometimes returns JSON that doesn't match the schema; Groq then
    # rejects it. Retry a couple of times with a fresh agent before giving up.
    last_error = None
    for attempt in range(3):
        try:
            agent = build_agent(make_tools(segments))
            result = agent(prompt, structured_output_model=Recipe)
            return result.structured_output, agent
        except Exception as e:  # noqa: BLE001
            last_error = e
            print(f"Attempt {attempt + 1} failed: {str(e)[:200]}")
    raise last_error


def transcript_to_recipe(transcript: dict) -> Recipe:
    """Recipe only (used by the Streamlit backup UI)."""
    return _run_agent(transcript)[0]


def build_recipe(transcript: dict) -> dict:
    """Recipe + what the agent did + the code-only honesty check (used by the web UI)."""
    recipe, agent = _run_agent(transcript)
    segments = transcript.get("segments", [])
    data = recipe.model_dump()
    data["checks"] = honesty_check(data, segments, transcript["text"])
    data["agent_steps"] = agent_steps(agent.messages, segments)
    return data


if __name__ == "__main__":
    import traceback

    with open("outputs/transcript.json", encoding="utf-8") as f:
        transcript = json.load(f)
    try:
        data = build_recipe(transcript)
    except Exception:
        # Save the full error so Claude can read it from the folder
        with open("outputs/last_error.txt", "w", encoding="utf-8") as f:
            f.write(traceback.format_exc())
        print("Failed. Full error saved to outputs/last_error.txt")
        raise
    print(json.dumps(data, ensure_ascii=False, indent=2))
    with open("outputs/recipe.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("Saved to outputs/recipe.json")
