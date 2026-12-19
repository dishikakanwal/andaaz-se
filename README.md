# Andaaz Se

> Turn a family cook's Hinglish voice into a recipe a beginner can actually follow.

Built for **AWS Winter Hacks 2026** (WeMakeDevs x AWS, 17–20 Dec 2026).

## The problem
<!-- 2 sentences: who (you, in a hostel, missing Mummy's gajar ka halwa this winter) and why "andaaz se" recipes are hard to learn -->

## What it does
<!-- 3 bullets, matching the demo video -->

## How it works
```
audio (phone recording)
   -> speech to text (Whisper)
   -> Strands Agent (AWS open source) -> structured recipe JSON
   -> Streamlit recipe card
```

## Where AWS fits
<!-- Each AWS tool or service, and why you chose it -->

## The hard part: vague quantities
<!-- How "thoda sa", "ek mutthi", "jab tak khushboo aaye" are kept, estimated and flagged -->

## Results (honest eval)
| Recording | True ingredients | Captured | Missed | Invented |
|---|---|---|---|---|
| | | | | |

## Limitations
<!-- What does not work yet -->

## AI tools used
<!-- Required by the hackathon rules: list each tool and what you used it for -->

## Credits and licences
<!-- Libraries, and consent from the person recorded -->

## Run it locally
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env    # then put your own key in .env
streamlit run app/streamlit_app.py
```
