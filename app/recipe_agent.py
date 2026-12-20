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
    raw_quote: str = Field(description="The cook's key original words for this step, at most 15 words, copied from the transcript")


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


class save_recipe(Recipe):  # noqa: N801
    """Strands names the structured-output tool after this class. The model once
    called "recipe" instead of "Recipe" and Groq rejected the call, so we use a
    clear snake_case tool name and tell the model to call it by name."""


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
15. Copy raw_quote exactly from the transcript: the app checks every quote against the recording afterwards and flags steps it cannot find.

Cues and details:
18. A cue is anything the cook says about HOW TO KNOW or WHAT TO WATCH: "jab ... ho jaaye", "... tak", "thodi nami rehni chahiye", "zyada mat bhoono warna sakht ho jaayega", "halka golden hone tak". Put it in sensory_cue of that step (in her words, translated simply), not only in the instruction.
19. "karchhi/करछी" is a ladle or stirring spoon. Never add details she did not say (no "wooden" spoon, no brand, no extra ingredient).
20. Write questions_for_cook in simple English (Hinglish words are fine), so a beginner can read them.

Finish:
21. When the recipe is ready, call the tool named exactly save_recipe (lowercase, with the underscore) once, with the whole recipe.

Amounts and ingredients:
23. amount always holds the number she said, even for household measures: "दो बड़े चम्मच घी" -> amount "2", unit "bada chammach"; "दो चमच बदाम" -> amount "2", unit "chammach".
24. Only list ingredients she names. Do not add water, salt or anything else she did not say to add.

Keep it short:
16. raw_quote and raw_phrase: copy a short piece (at most 15 words) EXACTLY from the timestamped transcript, in the SAME script (Devanagari stays Devanagari), character for character. Never retype it in Roman/Hinglish, translate it, or join bits from different places with commas, even if the user's corrections are written in Hinglish. The app searches the recording for this exact text.
22. List every ingredient separately, even if they are added together (badam, kaju and kishmish are three ingredients). If the same ingredient is used twice for different jobs (ghee for cooking and ghee for frying nuts), list it twice.
17. instruction: one or two short sentences. Do not repeat the same information in several fields.
"""


def build_model():
    """Pick the model behind the Strands agent. Set MODEL_PROVIDER in .env:
    groq (default, free) or bedrock (Amazon Bedrock, runs on your AWS account)."""
    load_dotenv()
    if os.getenv("MODEL_PROVIDER", "groq").lower() == "bedrock":
        from strands.models.bedrock import BedrockModel
        # Amazon Nova 2 Lite. From Mumbai (ap-south-1) it is reached through the
        # "global." cross-region inference profile.
        return BedrockModel(
            region_name=os.getenv("AWS_REGION", "ap-south-1"),
            model_id=os.getenv("BEDROCK_MODEL_ID", "global.amazon.nova-2-lite-v1:0"),
            max_tokens=int(os.getenv("MAX_TOKENS", "3500")),
            temperature=0.2,
        )
    return OpenAIModel(
        client_args={
            "api_key": os.environ["GROQ_API_KEY"],
            "base_url": "https://api.groq.com/openai/v1",
        },
        # Override in .env with GROQ_MODEL=... if Groq changes its model list
        model_id=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        # reasoning_effort=low: gpt-oss "thinks" before answering, and long thinking
        # used up the token budget on the 3-minute halwa recording (cut-off JSON).
        # Groq's free plan allows 8,000 tokens per minute, so keep requests small.
        params={"temperature": 0.2, "reasoning_effort": "low",
                "max_tokens": int(os.getenv("MAX_TOKENS", "3500"))},
    )


def model_name() -> str:
    """Shown in the UI so viewers can see which model wrote the recipe."""
    load_dotenv()
    if os.getenv("MODEL_PROVIDER", "groq").lower() == "bedrock":
        return "Amazon Bedrock: " + os.getenv("BEDROCK_MODEL_ID", "global.amazon.nova-2-lite-v1:0")
    return "Groq: " + os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def build_agent(tools: list | None = None) -> Agent:
    return Agent(model=build_model(), system_prompt=SYSTEM_PROMPT, tools=tools or [], callback_handler=None)


def format_transcript(transcript: dict) -> str:
    """Give the model timestamped segments so it can fill start_sec."""
    lines = [f"[{s['start']:.1f}s] {s['text'].strip()}" for s in transcript.get("segments", [])]
    return "\n".join(lines) or transcript["text"]


def _run_agent(transcript: dict):
    """Run the Strands agent (with its tools). Returns (Recipe, agent)."""
    # Send the timestamped transcript once. Only add the full text if the user
    # edited it, and the corrections box if they used it (halves the prompt size).
    text = transcript["text"].strip()
    original = (transcript.get("original_text") or "").strip()
    parts = ["Transcript with timestamps (seconds):\n" + format_transcript(transcript)]
    if "original_text" in transcript and text.startswith(original):
        extra = text[len(original):].strip()  # only the corrections box, if used
        if extra:
            parts.append(extra)
    else:  # text was edited (or we were called without the original): send it too
        parts.append("The user corrected the transcript; trust this text over the timestamped version "
                     "(use timestamps only for start_sec):\n" + text)
    prompt = "\n\n".join(parts)
    segments = transcript.get("segments", [])
    # The model sometimes returns JSON that doesn't match the schema; Groq then
    # rejects it. Retry a couple of times with a fresh agent before giving up.
    last_error = None
    for attempt in range(3):
        try:
            agent = build_agent(make_tools(segments))
            result = agent(prompt, structured_output_model=save_recipe)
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
    data["model"] = model_name()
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
