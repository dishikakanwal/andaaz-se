// Andaaz Se front end: upload -> transcribe -> review -> recipe card.
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let current = null; // recording id
const LABEL = { exact: "exact", approximate: "approximate", andaaz: "andaaz se" };

function show(stage) {
  for (const s of ["step-upload", "step-loading", "step-review"]) $(s).classList.toggle("hidden", s !== stage);
}
function error(msg) { $("error").textContent = msg; $("error").classList.remove("hidden"); }
function clearError() { $("error").classList.add("hidden"); }

async function api(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`);
  return data;
}

async function transcribe(id) {
  current = id;
  show("step-loading");
  $("loading-text").textContent = "Listening to the cook…";
  const t = await api(`/api/transcribe/${id}`, { method: "POST" });
  $("transcript").value = t.text;
  $("notes").value = "";
  $("review-audio").src = `/api/audio/${id}`;
  $("player").src = `/api/audio/${id}`;
  show("step-review");
}

async function handleFile(file) {
  clearError();
  try {
    show("step-loading");
    $("loading-text").textContent = "Uploading…";
    const form = new FormData();
    form.append("file", file);
    const { id } = await api("/api/upload", { method: "POST", body: form });
    await transcribe(id);
  } catch (e) { show("step-upload"); error(e.message); }
}

$("file").addEventListener("change", (e) => e.target.files[0] && handleFile(e.target.files[0]));
const drop = $("drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", (e) => e.dataTransfer.files[0] && handleFile(e.dataTransfer.files[0]));

$("sample").addEventListener("click", async () => {
  clearError();
  try { const { id } = await api("/api/sample", { method: "POST" }); await transcribe(id); }
  catch (e) { show("step-upload"); error(e.message); }
});

$("restart").addEventListener("click", () => { current = null; clearError(); show("step-upload"); $("file").value = ""; });

$("make").addEventListener("click", async () => {
  clearError();
  const btn = $("make");
  btn.disabled = true;
  show("step-loading");
  const msgs = ["Reading her words…", "Spotting the andaaz amounts…", "Writing it out step by step…", "Almost ready… (this can take up to a minute)"];
  let i = 0;
  $("loading-text").textContent = msgs[0];
  const timer = setInterval(() => { i = Math.min(i + 1, msgs.length - 1); $("loading-text").textContent = msgs[i]; }, 4000);
  try {
    const recipe = await api("/api/recipe", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: current, text: $("transcript").value, notes: $("notes").value }),
    });
    show("step-review");
    renderRecipe(recipe);
    loadBook();
  } catch (e) { show("step-review"); error(e.message); }
  finally { clearInterval(timer); btn.disabled = false; }
});

function ingredientHTML(ing, idx) {
  // skip the unit if the amount already says it ("half cup" + "cup")
  const unit = ing.unit && !String(ing.amount || "").toLowerCase().includes(ing.unit.toLowerCase()) ? ing.unit : "";
  const amount = [ing.amount, unit].filter(Boolean).join(" ") || "—";
  let chips = `<span class="chip ${esc(ing.precision)}">${esc(LABEL[ing.precision] || ing.precision)}</span>`;
  if (ing.not_said) chips += `<span class="chip check">⚠ not said by the cook (added by the AI)</span>`;
  else if (ing.amount_heard === false) chips += `<span class="chip check">amount not heard in recording</span>`;
  else if (ing.needs_confirmation) chips += `<span class="chip check">⚠ check with the cook</span>`;
  const est = ing.beginner_estimate ? `<div class="est">Beginner start: ${esc(ing.beginner_estimate)}</div>` : "";
  return `<label class="ing" for="ing-${idx}">
    <input type="checkbox" id="ing-${idx}">
    <div>
      <div class="ing-top"><span class="ing-name">${esc(ing.name)}</span><span class="ing-amt">${esc(amount)}</span></div>
      <div>${chips}</div>
      ${ing.raw_phrase ? `<div class="said">She said: “${esc(ing.raw_phrase)}”</div>` : ""}
      ${est}
    </div></label>`;
}

function stepHTML(step) {
  const cue = step.sensory_cue ? `<div class="cue cook">👀 <b>Her cue:</b> ${esc(step.sensory_cue)}</div>` : "";
  const tip = step.beginner_tip ? `<div class="cue ai">💡 <b>AI tip, not from the cook:</b> ${esc(step.beginner_tip)}</div>` : "";
  const hasTime = step.start_sec !== null && step.start_sec !== undefined;
  const play = hasTime && $("player").src ? `<button class="play" data-t="${Number(step.start_sec)}">▶ Hear her say it</button>` : "";
  return `<div class="step" id="step-${esc(step.number)}">
    <div class="step-num">${esc(step.number)}</div>
    <div>
      <div class="step-text">${esc(step.instruction)}</div>
      ${cue}${tip}
      ${step.heard === false ? `<div class="cue warn">⚠ Couldn't find these words in the recording. Check this step with the cook.</div>` : ""}
      <div class="step-foot"><span class="quote">“${esc(step.raw_quote)}”</span>${play}</div>
    </div></div>`;
}

function agentHTML(r) {
  const steps = r.agent_steps || [];
  const c = r.checks;
  if (!steps.length && !c) return "";
  const rows = steps.map((st) => {
    if (st.tool === "household_measures") {
      return `<div class="tool"><div class="tool-name">🥄 household_measures</div>
        <p class="muted">The agent looked up her kitchen measures instead of guessing:</p>
        <ul>${st.results.map((x) => `<li><b>${esc(x.asked)}</b> → ${esc(x.answer)}</li>`).join("")}</ul></div>`;
    }
    const found = st.results.filter((x) => x.found).length;
    return `<div class="tool"><div class="tool-name">🎧 find_in_recording</div>
      <p class="muted">The agent looked up ${st.results.length} of her phrases in the recording to time each step: <b>${found}</b> matched on the first try. The honesty check below re-checks the final steps.</p></div>`;
  }).join("");
  const check = c ? `<div class="tool"><div class="tool-name">✅ Honesty check (plain code, no AI)</div>
      <ul>
        <li><b>${c.steps_found_in_recording} of ${c.steps_total}</b> steps found in the recording (her words searched and timed for "Hear her say it")${c.steps_not_checked ? `, ${c.steps_not_checked} not checked (quote not in the recording's script)` : ""}</li>
        <li><b>${c.exact_amounts_checked}</b> exact amount${c.exact_amounts_checked === 1 ? "" : "s"} checked against the recording${c.amounts_not_heard.length
          ? `, <b>${c.amounts_not_heard.length}</b> not heard: ${c.amounts_not_heard.map(esc).join(", ")}` : ", all heard"}</li>
        ${(c.ingredients_not_said || []).length ? `<li>⚠ <b>${c.ingredients_not_said.length}</b> ingredient the cook never named, flagged on the card: ${c.ingredients_not_said.map(esc).join(", ")}</li>` : "<li>Every ingredient comes from her words</li>"}
      </ul></div>` : "";
  return `<section class="agent"><h3>How the recipe was made</h3>
    <p class="muted">A Strands agent (AWS open source)${r.model ? ` running on <b>${esc(r.model)}</b>` : ""} wrote this recipe. Before writing, it called these tools:</p>
    ${r.saved_to ? `<p class="muted">The recording, transcript and recipe are stored in Amazon S3 at <code>${esc(r.saved_to)}</code>.</p>` : ""}
    <div class="tools">${rows || "<p class='muted'>The agent called no tools this time.</p>"}${check}</div></section>`;
}

function renderRecipe(r) {
  const toCheck = r.ingredients.filter((i) => i.needs_confirmation).length;
  const mis = (r.possible_mishearings || []).map((m) =>
    `<div class="mis">${Object.values(m).map(esc).join(" → ")}</div>`).join("") || "<p class='muted'>None spotted.</p>";
  const questions = (r.questions_for_cook || []).map((q) => `<div class="sticky">${esc(q)}</div>`).join("");
  $("recipe").innerHTML = `
    <div class="recipe-hero">
      <p class="eyebrow">From the family kitchen</p>
      <h2>${esc(r.title)}</h2>
      <div class="meta">
        ${r.serves ? `<span>🍽️ Serves <b>${esc(r.serves)}</b></span>` : ""}
        <span>🧺 <b>${r.ingredients.length}</b> ingredients</span>
        <span>👩‍🍳 <b>${r.steps.length}</b> steps</span>
        <span>⚠️ <b>${toCheck}</b> to check with the cook</span>
        ${r.saved_to ? `<span title="${esc(r.saved_to)}">☁️ Saved to <b>Amazon S3</b></span>` : ""}
      </div>
      ${r.save_error ? `<p class="muted">${esc(r.save_error)}</p>` : ""}
      <div class="legend">
        <span class="chip exact">exact: she said a clear amount</span>
        <span class="chip approximate">approximate: household measure</span>
        <span class="chip andaaz">andaaz se: by feel, start small</span>
      </div>
      <div class="recipe-actions">
        <button class="btn ghost" onclick="window.print()">🖨️ Print recipe</button>
        <a class="btn ghost" href="#start">＋ New recording</a>
      </div>
    </div>
    <div class="cols">
      <aside class="ingredients">
        <h3 class="col-title">Ingredients</h3>
        ${r.ingredients.map(ingredientHTML).join("")}
      </aside>
      <section>
        <h3 class="col-title">Method</h3>
        ${r.steps.map(stepHTML).join("")}
      </section>
    </div>
    ${questions ? `<section class="ask"><h3>Ask the cook</h3><p class="muted">The recording left these unclear. Ask her next time you call home.</p><div class="notes">${questions}</div></section>` : ""}
    ${agentHTML(r)}
    <details class="behind"><summary>Behind the scenes</summary>
      <p class="muted">Words the speech recogniser probably misheard:</p>${mis}
      <p class="muted">The recipe was built by a Strands agent and checked against a fixed recipe schema.</p>
    </details>`;
  $("recipe").classList.remove("hidden");
  $("recipe").querySelectorAll(".ing input").forEach((cb) =>
    cb.addEventListener("change", () => cb.closest(".ing").classList.toggle("done", cb.checked)));
  $("recipe").querySelectorAll(".play").forEach((b) => b.addEventListener("click", () => playFrom(b)));
  requestAnimationFrame(() => $("recipe").scrollIntoView({ behavior: "smooth", block: "start" }));
}

function playFrom(btn) {
  const p = $("player");
  document.querySelectorAll(".step.playing").forEach((s) => s.classList.remove("playing"));
  document.querySelectorAll(".play").forEach((b) => (b.textContent = "▶ Hear her say it"));
  if (!p.paused && btn.dataset.playing === "1") { p.pause(); btn.dataset.playing = "0"; return; }
  document.querySelectorAll(".play").forEach((b) => (b.dataset.playing = "0"));
  p.currentTime = Math.max(0, Number(btn.dataset.t) - 0.3);
  p.play();
  btn.dataset.playing = "1";
  btn.textContent = "⏸ Pause";
  btn.closest(".step").classList.add("playing");
}
$("player").addEventListener("pause", () => {
  document.querySelectorAll(".play").forEach((b) => { b.textContent = "▶ Hear her say it"; b.dataset.playing = "0"; });
  document.querySelectorAll(".step.playing").forEach((s) => s.classList.remove("playing"));
});

async function loadBook() {
  try {
    const items = await api("/api/recipes");
    if (!items.length) return;
    $("book-list").innerHTML = items.map((it) =>
      `<button class="book-card" data-id="${esc(it.id)}">📖 ${esc(it.title)}</button>`).join("");
    $("book-list").querySelectorAll(".book-card").forEach((b) => b.addEventListener("click", async () => {
      const r = await api(`/api/recipes/${b.dataset.id}`);
      $("player").src = `/api/audio/${b.dataset.id}`;
      renderRecipe(r);
    }));
  } catch (e) { /* recipe book is optional */ }
}
loadBook();
