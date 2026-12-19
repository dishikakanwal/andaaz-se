# Andaaz Se 🍲

**Turn Mummy's cooking talk into a recipe you can actually follow.**

Built for **AWS Winter Hacks 2026** (WeMakeDevs x AWS).
**Watch the 3-minute demo:** [link]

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
| ▶ **Hear the cook say this** | Plays the exact moment in the recording for that step |
| ❓ **Questions to ask the cook** | Everything the recording left unclear |

---

## How to use it (4 steps)

1. **Upload** a recording from your phone (wav, m4a, mp3).
2. **Listen:** the app writes down what was said.
3. **Check:** speech recognition makes mistakes. Fix any wrong words, or just type a correction in Hinglish, e.g. `kutawa darakh = kuta hua adrak`.
4. **Make my recipe:** get your recipe card.

---

## How it works

```
📱 Phone recording
      │
      ▼
🎧 Speech-to-text (Whisper)          → writes down what the cook said, with timestamps
      │
      ▼
✍️  You check and correct it          → fix misheard words in Hinglish
      │
      ▼
🤖 Strands Agent (AWS open source)   → turns the talk into a structured recipe
      │
      ▼
🍲 Recipe card in the browser (Streamlit)
```

---

## Where AWS fits

The hackathon counts AWS open-source tools as well as AWS cloud services, and scores local and deployed projects the same.

- **[Strands Agents](https://strandsagents.com)**, AWS's open-source framework for building AI agents, is the brain of the app. It reads the messy transcript and returns a recipe in a fixed format (ingredients, steps, cues, questions), checked against a Pydantic schema, and it retries if the AI's answer doesn't fit that format.
- **Why Strands:** it lets the same agent code run on different models. Today it uses a free model on Groq; switching to Amazon Bedrock means swapping only the model object, not the agent logic.
- **Ready for Amazon S3:** `app/storage.py` saves each recording, transcript and recipe to an S3 bucket and powers a "Family recipe book" sidebar. It switches on when `S3_BUCKET` is set in `.env`. I could not enable it for the demo because creating an AWS account needed a payment method.

---

## What was hard (and how I handled it)

**1. "Andaaz se" amounts.** Turning "thoda sa" into "2 tbsp" changes the recipe. So every ingredient keeps the cook's exact words, a precision level, and a "check with the cook" flag. The AI is told never to invent an amount.

**2. Speech recognition mishears Hindi.** In testing, "कूटा हुआ अदरक" (crushed ginger) was heard as "कुटावा दरख", and the AI then guessed it was cinnamon. No prompt can fix a word the recording lost, so I added a **check-and-correct step** where you type fixes in plain Hinglish.

**3. The same recording gave different results.** Speech-to-text gave a slightly different transcript on each run, and once added the word "subscribe", which nobody said. Each recording is now transcribed once and saved, so results stay the same, and the AI is told to ignore such phrases.

**4. The AI made up cooking cues.** An early version showed "when the sugar dissolves" as if the cook had said it. Now the cook's cues and AI tips are shown separately.

---

## How well does it work?

Tested on real recordings. "Invented" means the app added something the cook never said.

| Recording | Ingredients the cook mentioned | Captured correctly | Missed | Invented |
|---|---|---|---|---|
| Chai (my voice, 74 s) | [ ] | [ ] | [ ] | [ ] |
| Gajar ka halwa (my mom) | [ ] | [ ] | [ ] | [ ] |

---

## Limitations

- It only hears the recording. If the cook shows an amount with her hand ("itna"), the app can't see it.
- Background noise (pressure cooker, exhaust fan) makes speech-to-text worse.
- Beginner starting points are suggestions, not the cook's measurements. That's why they are flagged.

---

## AI tools used

- **Claude Code (Anthropic):** [describe honestly how you used it]
- Inside the app: **Whisper large-v3** (speech-to-text) and **gpt-oss-120b** (the model behind the agent), both run on Groq's free API.

## Credits

Built with Strands Agents, Streamlit, Pydantic and the Groq Python SDK. Recordings are used with the speaker's permission.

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

Open `.env` and paste your Groq key after `GROQ_API_KEY=`. Then:

```bash
streamlit run app/streamlit_app.py
```

Your browser opens the app. Try it with `samples/chai.wav`.
