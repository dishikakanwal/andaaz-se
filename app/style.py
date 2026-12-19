"""Visual styling for the Streamlit app: warm kitchen colours, card layout."""
import html

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Inter:wght@400;500;600&family=Noto+Sans+Devanagari:wght@400;500&display=swap');

html, body, [class*="css"], .stMarkdown, p, li, label, textarea, input {
  font-family: 'Inter', 'Noto Sans Devanagari', sans-serif;
}
#MainMenu, footer, header [data-testid="stToolbar"] { visibility: hidden; }
.block-container { padding-top: 2rem; max-width: 760px; }

.hero { text-align: center; padding: 1.2rem 0 0.6rem; }
.hero h1 { font-family: 'Fraunces', serif; font-size: 3rem; margin: 0; color: #3A2A1C; }
.hero .tag { color: #8A6A4F; font-size: 1.05rem; margin-top: .3rem; }
.hero .hi { font-family: 'Noto Sans Devanagari', sans-serif; color: #C8551B; font-size: 1.1rem; }

.stepper { display: flex; gap: .5rem; justify-content: center; margin: 1rem 0 1.4rem; flex-wrap: wrap; }
.stepper span { padding: .3rem .8rem; border-radius: 999px; font-size: .85rem;
  background: #F3E6D3; color: #8A6A4F; }
.stepper span.on { background: #C8551B; color: #fff; }

.section-title { font-family: 'Fraunces', serif; font-size: 1.5rem; margin: 1.6rem 0 .6rem; color: #3A2A1C; }

.card { background: #FFFDF9; border: 1px solid #EADBC6; border-radius: 16px;
  padding: 1rem 1.2rem; margin-bottom: .7rem; box-shadow: 0 1px 2px rgba(58,42,28,.05); }
.recipe-title { font-family: 'Fraunces', serif; font-size: 2.1rem; margin: .2rem 0 0; }
.serves { color: #8A6A4F; }

.ing { display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; }
.ing .name { font-weight: 600; font-size: 1.05rem; }
.ing .amt { font-weight: 600; color: #3A2A1C; white-space: nowrap; }
.said { color: #8A6A4F; font-size: .9rem; margin-top: .25rem; font-family: 'Noto Sans Devanagari', 'Inter', sans-serif; }
.est { font-size: .9rem; margin-top: .2rem; color: #5B4632; }

.chip { display: inline-block; font-size: .75rem; font-weight: 600; padding: .12rem .55rem;
  border-radius: 999px; margin-right: .3rem; }
.chip.exact { background: #E3F1E0; color: #2F6B2A; }
.chip.approximate { background: #FBF0C9; color: #7A5A00; }
.chip.andaaz { background: #FBE1CF; color: #A2440F; }
.chip.check { background: #FDE3E3; color: #9B2C2C; }
.chip.confirmed { background: #DDEBFA; color: #1F4E8C; }

.step { display: flex; gap: .9rem; }
.step .num { flex: 0 0 2rem; height: 2rem; border-radius: 50%; background: #C8551B; color: #fff;
  display: flex; align-items: center; justify-content: center; font-weight: 600; }
.step .body { flex: 1; }
.step .instr { font-size: 1.05rem; font-weight: 500; }
.cue { margin-top: .35rem; font-size: .92rem; padding: .3rem .6rem; border-radius: 8px; }
.cue.cook { background: #EEF4E6; color: #355E1F; }
.cue.ai { background: #F1ECF7; color: #5B3F86; }
.quote { color: #8A6A4F; font-size: .85rem; margin-top: .35rem; font-style: italic;
  font-family: 'Noto Sans Devanagari', 'Inter', sans-serif; }

.question { border-left: 4px solid #C8551B; }
.legend { color: #8A6A4F; font-size: .85rem; margin-bottom: .6rem; }
</style>
"""

LABEL = {"exact": "exact", "approximate": "approximate", "andaaz": "andaaz se"}


def e(text) -> str:
    return html.escape(str(text)) if text is not None else ""


def hero(step: int) -> str:
    steps = ["1 · Upload", "2 · Listen", "3 · Check", "4 · Recipe"]
    pills = "".join(f'<span class="{"on" if i + 1 <= step else ""}">{s}</span>' for i, s in enumerate(steps))
    return f"""
<div class="hero">
  <h1>🍲 Andaaz Se</h1>
  <div class="hi">अंदाज़ से</div>
  <div class="tag">Record the cook talking. Get a recipe you can actually follow,<br>
  with every "andaaz se" amount kept honest.</div>
</div>
<div class="stepper">{pills}</div>
"""


def ingredient_card(ing: dict) -> str:
    amount = " ".join(x for x in [ing.get("amount"), ing.get("unit")] if x) or "—"
    chips = f'<span class="chip {e(ing["precision"])}">{e(LABEL.get(ing["precision"], ing["precision"]))}</span>'
    if ing.get("confirmed_by_cook"):
        chips += '<span class="chip confirmed">✓ confirmed by the cook</span>'
    elif ing.get("needs_confirmation"):
        chips += '<span class="chip check">⚠ check with the cook</span>'
    est = f'<div class="est">Beginner start: {e(ing["beginner_estimate"])}</div>' if ing.get("beginner_estimate") else ""
    return f"""
<div class="card">
  <div class="ing"><div class="name">{e(ing["name"])}</div><div class="amt">{e(amount)}</div></div>
  <div style="margin-top:.35rem">{chips}</div>
  <div class="said">She said: “{e(ing["raw_phrase"])}”</div>
  {est}
</div>
"""


def step_card(step: dict) -> str:
    cue = f'<div class="cue cook">👀 The cook\'s cue: {e(step["sensory_cue"])}</div>' if step.get("sensory_cue") else ""
    tip = f'<div class="cue ai">💡 AI tip, not from the cook: {e(step["beginner_tip"])}</div>' if step.get("beginner_tip") else ""
    ts = f'{step["start_sec"]:.0f}s · ' if step.get("start_sec") is not None else ""
    return f"""
<div class="card"><div class="step">
  <div class="num">{e(step["number"])}</div>
  <div class="body">
    <div class="instr">{e(step["instruction"])}</div>
    {cue}{tip}
    <div class="quote">{e(ts)}“{e(step["raw_quote"])}”</div>
  </div>
</div></div>
"""
