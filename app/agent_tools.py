"""Tools the Strands agent can call, plus a code-only honesty check.

Why tools: the model should not guess what "1 katori" means or where in the
audio a step was said. It asks these functions, and we can show every call.

YOUR JOB: review the HOUSEHOLD_MEASURES table below. These are rough Indian
kitchen conversions written by Claude; change any value you or your mom
disagree with. Judges may ask where the numbers come from.
"""
import re
from difflib import SequenceMatcher

from strands import tool

# term (and spellings) -> what a beginner can start with
HOUSEHOLD_MEASURES = [
    (("chhota chammach", "chota chammach", "छोटा चम्मच", "teaspoon", "tsp"), "about 1 teaspoon (5 ml)"),
    (("bada chammach", "बड़ा चम्मच", "tablespoon", "tbsp"), "about 1 tablespoon (15 ml)"),
    (("chammach", "chamach", "चम्मच", "spoon"), "a 'chammach' can mean a teaspoon (5 ml) or a tablespoon (15 ml); start with a teaspoon and ask the cook"),
    (("katori", "कटोरी", "bowl"), "about 150 ml (a small steel katori, roughly 2/3 cup)"),
    (("glass", "gilas", "गिलास"), "about 200-250 ml"),
    (("cup", "kap", "कप"), "a chai cup is about 120-150 ml; a measuring cup is 240 ml"),
    (("mutthi", "muthi", "मुट्ठी", "handful"), "about 1/4 cup (one adult handful)"),
    (("chutki", "चुटकी", "pinch"), "about 1/8 teaspoon (what fits between thumb and two fingers)"),
    (("inch", "इंच"), "a 1-inch piece is about the size of the top of your thumb"),
    (("thoda sa", "thoda", "थोड़ा", "थोड़ा सा", "a little"), "no fixed amount: start with the smallest sensible amount and add more"),
    (("andaaz", "andaz", "अंदाज़", "अंदाज"), "by feel: no fixed amount, start small and taste"),
]

# words the cook may use for numbers (for the honesty check)
NUMBER_WORDS = {
    "1/2": ["आधा", "आधी", "aadha", "adha", "half", "½", "1/2"],
    "1/4": ["पाव", "chauthai", "quarter", "1/4"],
    "1": ["एक", "ek", "one", "1"], "2": ["दो", "do", "two", "2"], "3": ["तीन", "teen", "three", "3"],
    "4": ["चार", "char", "chaar", "four", "4"], "5": ["पांच", "पाँच", "paanch", "five", "5"],
    "6": ["छह", "chhe", "six", "6"], "7": ["सात", "saat", "seven", "7"], "8": ["आठ", "aath", "eight", "8"],
    "9": ["नौ", "nau", "nine", "9"], "10": ["दस", "das", "ten", "10"],
}


def lookup_measure(term: str) -> str:
    t = term.lower().strip()
    for names, meaning in HOUSEHOLD_MEASURES:
        if any(n in t for n in names):
            return meaning
    return "not in our table: ask the cook"


PUNCT = r"[।॥,.!?;:\"'“”‘’()\[\]\-–—…]"


def _clean(text: str) -> str:
    # strip punctuation only (\W would also strip Hindi vowel signs)
    return " ".join(re.sub(PUNCT, " ", text.lower()).split())


def best_match(phrase: str, segments: list[dict]) -> dict:
    """Find where in the recording a phrase was said (fuzzy, handles small ASR differences)."""
    target = _clean(phrase)
    best = {"found": False, "start_sec": None, "said": "", "score": 0.0}
    if not target:
        return best
    # try single segments and pairs of neighbouring segments (a sentence can be split)
    # single segments first, so a tie keeps the exact segment (and its start time)
    windows = [(i, i) for i in range(len(segments))] + [(i, i + 1) for i in range(len(segments) - 1)]
    for i, j in windows:
        seg = segments[i]
        text = " ".join(s["text"] for s in segments[i:j + 1])
        cand = _clean(text)
        score = 1.0 if target in cand else SequenceMatcher(None, target, cand).ratio()
        if score > best["score"]:
            start = float(seg["start"])
            pos = cand.find(target)
            first = _clean(seg["text"])
            if pos > 0 and first and seg.get("end"):
                # the phrase starts part-way into this segment: estimate when
                frac = min(pos / len(first), 1.0)
                start += frac * (float(seg["end"]) - start)
            best = {"found": score >= 0.6, "start_sec": round(start, 1),
                    "said": text.strip(), "score": round(score, 2)}
    if not best["found"]:
        best["start_sec"] = None
    return best


def make_tools(segments: list[dict]):
    """Tools are built per recording so find_in_recording searches the right audio."""

    @tool
    def household_measures(terms: list[str]) -> dict:
        """Convert Indian household measures or vague amounts (chammach, katori, mutthi, chutki,
        thoda sa, inch...) into a beginner-friendly estimate. Pass ALL terms in one call.

        Args:
            terms: Every household or vague measure the cook used, as she said it.
        """
        return {t: lookup_measure(t) for t in terms}

    @tool
    def find_in_recording(phrases: list[str]) -> dict:
        """Find when the cook said each phrase in the recording. Returns the time in seconds and
        her exact words, or found=false if she never said it. Pass ALL phrases in one call.

        Args:
            phrases: The cook's words for each step, copied from the transcript.
        """
        return {p: best_match(p, segments) for p in phrases}

    return [household_measures, find_in_recording]


def _amount_said(amount: str, text: str) -> bool:
    """True if the number in `amount` appears in what the cook said (digits or words)."""
    text_l = text.lower()
    tokens = re.findall(r"\d+/\d+|\d+(?:\.\d+)?|½|[a-z]+", amount.lower())
    numbers = [t for t in tokens if re.match(r"[\d½]", t) or t in ("half", "quarter", "one", "two", "three", "four", "five")]
    if not numbers:
        return True  # e.g. "a pinch": nothing numeric to check
    for n in numbers:
        key = {"½": "1/2", "half": "1/2", "0.5": "1/2", "quarter": "1/4", "0.25": "1/4"}.get(n, n)
        words = NUMBER_WORDS.get(key, [key])
        if not any(re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", text_l) for w in words):
            return False
    return True


def honesty_check(recipe: dict, segments: list[dict], full_text: str) -> dict:
    """Plain code, no AI: check the recipe against the recording. Edits recipe in place."""
    full_norm = _clean(full_text)
    quotes_found = 0
    for step in recipe["steps"]:
        m = best_match(step.get("raw_quote", ""), segments)
        in_text = bool(step.get("raw_quote")) and _clean(step["raw_quote"]) in full_norm
        step["heard"] = m["found"] or in_text
        if m["found"]:
            step["start_sec"] = m["start_sec"]  # trust the recording, not the model's guess
        quotes_found += step["heard"]
    not_said = []
    for ing in recipe["ingredients"]:
        if ing.get("amount") and ing.get("precision") == "exact":
            ok = _amount_said(ing["amount"], ing.get("raw_phrase", "") + " " + full_text)
            ing["amount_heard"] = ok
            if not ok:
                ing["needs_confirmation"] = True
                not_said.append(ing["name"])
    return {
        "steps_total": len(recipe["steps"]),
        "steps_found_in_recording": quotes_found,
        "exact_amounts_checked": sum(1 for i in recipe["ingredients"] if "amount_heard" in i),
        "amounts_not_heard": not_said,
    }


def agent_steps(messages: list[dict], segments: list[dict]) -> list[dict]:
    """List the tool calls the Strands agent made, so the UI can show its work.

    The tools are plain functions, so we re-run them on the same input to get
    tidy results for display (same answer the agent got).
    """
    steps = []
    for msg in messages:
        for block in msg.get("content", []):
            use = block.get("toolUse")
            if not use:
                continue
            args = use.get("input") or {}
            if use.get("name") == "household_measures":
                terms = args.get("terms", [])
                steps.append({"tool": "household_measures",
                              "results": [{"asked": t, "answer": lookup_measure(t)} for t in terms]})
            elif use.get("name") == "find_in_recording":
                phrases = args.get("phrases", [])
                steps.append({"tool": "find_in_recording",
                              "results": [{"asked": p, **best_match(p, segments)} for p in phrases]})
    return steps
