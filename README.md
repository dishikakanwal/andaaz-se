# Andaaz Se 🍲

**Turn Mummy's cooking talk into a recipe you can actually follow.**

Built for **AWS Winter Hacks 2026** (WeMakeDevs x AWS).
**Watch the 3-minute demo:** https://youtu.be/59ESVYfYXR4

### At a glance

| | |
|---|---|
| **Who it's for** | Students and anyone living away from home who want a family recipe the way Mummy makes it |
| **What it does** | Turns a spoken Hindi/Hinglish recipe into a recipe card that keeps vague amounts honest ("andaaz se") and flags anything the AI made up |
| **Built on AWS** | **Strands Agents** (AWS open source): a tool-using agent with structured output. **Amazon S3**: a private bucket that stores every recording, transcript and recipe |
| **Results** | Halwa recording (3 min 15 s): 8 of 8 ingredients, 14 of 14 steps found in the recording, the 1 invented ingredient flagged. Chai (74 s): 6 of 6, 9 of 9 |

---

## The problem, in one story

Every winter, my mom makes gajar ka halwa. She never measures anything. She says things like:

> *"Ghee andaaz se daalo, jab tak khushboo na aaye."*
> (Add ghee by feel, until it smells right.)

When I am away from home and want to make it myself, there is no written recipe. Online recipes are not *hers*. And if I just write "2 tbsp ghee", I have made up a number she never said.

**Andaaz Se** solves this. You record the cook talking while they cook, and the app turns it into a clear recipe, while being honest about what she actually said and what is a guess.

---

## What you get

Upload a recording, and you get a recipe card where:

| You see | What it means |
|---|---|
| 🟢 **exact** | The cook gave a clear amount ("one tablespoon sugar") |
| 🟡 **approximate** | A rough household measure ("ek chammach", which could be a teaspoon or a tablespoon) |
| 🟠 **andaaz se** | A vague amount ("thoda sa adrak"). You get a safe starting point for a beginner |
| ⚠️ **check with the cook** | The app is not sure, so ask her |
| 👀 **The cook's cue** | How *she* knows it's ready, in her own words |
| 💡 **AI tip** | A suggestion from the AI, clearly labelled, never mixed up with her words |
| ▶ **Hear her say it** | Plays the exact moment in the recording for that step |
| ❓ **Ask the cook** | Everything the recording left unclear |
| ✅ **How the recipe was made** | Which tools the agent used, and an honesty check of the recipe against the recording |

---

## How to use it (4 steps)

1. **Upload** a recording from your phone (wav, m4a, mp3).
2. **Listen:** the app writes down what was said.
3. **Check:** speech recognition makes mistakes. Fix any wrong words, or just type a correction in Hinglish, e.g. `kutawa darakh = kuta hua adrak`.
4. **Make my recipe:** get your recipe card.

---

## How it works

```
📱 Phone recording (Hinglish, while she cooks)
      │
      ▼
🎧 Speech-to-text (Whisper large-v3)   → what she said, with timestamps
      │
      ▼
✍️  You check and correct it            → fix misheard words in plain Hinglish
      │
      ▼
🤖 Strands Agent (AWS open source)
      ├─ tool: household_measures       → "1 katori", "ek mutthi" → beginner estimate from our own table
      └─ returns a recipe in a fixed format (Pydantic schema)
      │
      ▼
✅ Honesty check (plain code, no AI)    → finds every step in the recording (and times it for "Hear her say it"),
                                          checks every exact amount was really said, flags ingredients she never named
      │
      ▼
🍲 Recipe card in the browser (FastAPI + HTML/CSS/JS)
      │
      ▼
☁️ Amazon S3                            → recording + transcript + recipe saved to the family recipe book
```

---

## Where AWS fits

The hackathon counts AWS open-source tools as well as AWS cloud services, and scores local and deployed projects the same.

**[Strands Agents](https://strandsagents.com)**, AWS's open-source framework for building AI agents, is the core of Andaaz Se (`app/recipe_agent.py`, `app/agent_tools.py`):

- **The agent uses a tool instead of guessing.** Before writing the recipe, it calls `household_measures` (a plain Python function turned into a tool with Strands' `@tool` decorator) to turn kitchen words like "bada chammach" or "chutki" into a beginner estimate from a table we wrote.
- **Its answer is checked, not trusted.** After the agent finishes, plain code searches the recording for each step's quote (`find_in_recording`), checks the amounts, and flags anything she never said. (`find_in_recording` started as a second agent tool, but on a 3-minute recording the extra round trip went over Groq's free limit of 8,000 tokens a minute, so it now runs in code.)
- **Structured output.** Strands returns the recipe as a validated Pydantic object (ingredients, steps, cues, questions), and the app retries if the model's answer doesn't fit.
- **You can see the agent work.** The "How the recipe was made" panel lists every tool call the agent made, read from the Strands conversation history.
- **Why Strands:** the same agent code runs on any model. It uses a free model on Groq by default. Setting `MODEL_PROVIDER=bedrock` in `.env` swaps only the model object to Amazon Bedrock (Amazon Nova 2 Lite), with the agent and its tools unchanged (`build_model()` in `app/recipe_agent.py`). I tried this on 20 Dec, but my new Free-plan AWS account returned "Operation not allowed" for Bedrock, so the demo runs on Groq. Recipes made from now on show which model wrote them.
- **Amazon S3 keeps the family recipe book.** Every time a recipe is made, the original recording, its transcript and the recipe are saved to a private S3 bucket in Mumbai (`ap-south-1`), under `recordings/`, `transcripts/` and `recipes/` (`app/storage.py`). The app uses a separate IAM user that can only read and write that one bucket. The recipe card shows "☁️ Saved to Amazon S3". S3 is optional: without `S3_BUCKET` in `.env`, the app still works and saves locally.

---

## What was hard (and how I handled it)

**1. "Andaaz se" amounts.** Turning "thoda sa" into "2 tbsp" changes the recipe. So every ingredient keeps the cook's exact words, a precision level, and a "check with the cook" flag. The AI is told never to invent an amount.

**2. Speech recognition mishears Hindi.** In testing, "कूटा हुआ अदरक" (crushed ginger) was heard as "कुटावा दरख", and the AI then guessed it was cinnamon. No prompt can fix a word the recording lost, so I added a **check-and-correct step** where you type fixes in plain Hinglish.

**3. The same recording gave different results.** Speech-to-text gave a slightly different transcript on each run, and once added the word "subscribe", which nobody said. Each recording is now transcribed once and saved, so results stay the same, and the AI is told to ignore such phrases.

**4. The AI made up cooking cues.** An early version showed "when the sugar dissolves" as if the cook had said it. Now the cook's cues and AI tips are shown separately.

**5. Trusting the AI's answer.** Telling a model "don't invent things" is not proof. So after the agent finishes, plain code (no AI) checks the recipe against the recording: every step must match words the cook really said, and every "exact" amount must be heard in the recording. Anything that fails is flagged on the card.

---

## How well does it work?

Tested on two real recordings. "Invented" means the app added something the cook never said. Both recordings are in my voice: the halwa is my mom's recipe, spoken the way she tells it.

| Recording | Ingredients the cook named | Captured with her amount | Missed | Invented by the AI | Steps found in the recording |
|---|---|---|---|---|---|
| Chai, my voice, 74 s | 6 | 6 | 0 | 0 | 9 of 9 |
| Gajar ka halwa, my mom's recipe in my voice, 3 min 15 s | 8 | 8 | 0 | 1 ("water as needed"), **flagged by the honesty check** | 14 of 14 |

What the halwa test showed (3 runs on the same recording):
- **Speech-to-text** (Whisper) got every number right (1 kilo, 2 bade chammach, 1 cup / 200 g, 250 g, 2 chammach), but misheard about 8 words ("काजर" for गाजर, "कीपी खल जाए" for घी पिघल जाए, "विटा" for बेटा) and **lost 15 seconds** (1:27 to 1:42, two cooking steps). Typing those back in the Hinglish corrections box fixed all of it.
- **Run 1** (no corrections): all 8 ingredients and amounts right, but the two lost steps were missing, and "bada chammach" was turned into teaspoons because the measures table did not know Hindi spellings like "चमबच". Fixed.
- **Run 2** (with corrections): the AI retyped the cook's quotes in Roman Hinglish, so the honesty check could not find them in the recording. Fixed by telling it to copy quotes exactly and by marking such steps "not checked" instead of raising false alarms.
- **Final run:** the AI dropped the number in "दो बड़े चम्मच" and added water as an ingredient. The code now reads the number back from her words, and the honesty check flagged the water on the card.

---

## Limitations

- It only hears the recording. If the cook shows an amount with her hand ("itna"), the app can't see it.
- Background noise (pressure cooker, exhaust fan) makes speech-to-text worse.
- Beginner starting points are suggestions, not the cook's measurements. That's why they are flagged.
- The AI's answer changes a little between runs (once sugar was "exact", once "approximate"). The honesty check catches invented amounts and ingredients, but not every wording change.
- Hindi speech-to-text loses or mishears some words, so the check-and-correct step matters. Tested on only two recordings so far.
- On Groq's free plan (8,000 tokens a minute), a 3-minute recording takes about a minute to turn into a recipe.

---

## AI tools used

- **Claude Code (Anthropic):** 
- Code Assistance: Claude helped in writing the FastAPI server, HTML/CSS/JS UI, Strands agent and Streamlit backup.
- Debugging: Claude helped identify and fix errors related to token limits, tool names, romanised quotes, and hallucinated ingredients.
- Video and thumbnail: Claude helped with editing the demo video and making the thumbnail.

- Inside the app: **Whisper large-v3** (speech-to-text) and **gpt-oss-120b** (the model behind the agent), both run on Groq's free API.

## Credits

Built with Strands Agents, FastAPI, Streamlit, Pydantic and the Groq Python SDK. Recordings are used with the speaker's permission.

---

## Run it on your computer

You need Python 3.11 or newer and a free Groq API key from [console.groq.com](https://console.groq.com).

```bash
git clone https://github.com/dishikakanwal/andaaz-se
cd andaaz-se
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # Mac/Linux: cp .env.example .env
```

Open `.env` and paste your Groq key after `GROQ_API_KEY=`. Then start the app:

```bash
.venv\Scripts\python.exe -m uvicorn server:app --app-dir app --port 8000
```

Open http://localhost:8000 and click **"Try it with a sample: making chai"**.

A simpler backup version also exists: `streamlit run app/streamlit_app.py`.
