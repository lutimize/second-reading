// Second Reading demo. Draws the recorded runs at once, then runs the tool's own Python code again in a worker and compares.
const ROOT = new URL("../", import.meta.url);
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const json = async (path) => { const r = await fetch(new URL(path, ROOT)); if (!r.ok) throw new Error(`${path}: ${r.status}`); return r.json(); };
const stable = (v) => Array.isArray(v) ? `[${v.map(stable).join(",")}]` : v && typeof v === "object" ? `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${stable(v[k])}`).join(",")}}` : JSON.stringify(v);
const same = (a, b) => stable(a) === stable(b);
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const day = (iso) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${MONTHS[m - 1]} ${y}`; };
const of = (s) => s.replace("/", " of ");
const ARROW = '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 6h7M6 3l3 3-3 3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';

// ---- the worker that runs the Python code
const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
let seq = 0; const waiting = new Map();
let pyReady = new Promise((resolve, reject) => {
  const first = ({ data }) => { if ("ready" in data) { worker.removeEventListener("message", first); data.ready ? resolve() : reject(new Error(data.error)); } };
  worker.addEventListener("message", first);
});
worker.addEventListener("message", ({ data }) => {
  if (!("id" in data)) return;
  const w = waiting.get(data.id); waiting.delete(data.id);
  data.error ? w.reject(new Error(data.error)) : w.resolve(data.result);
});
const py = (op, args) => pyReady.then(() => new Promise((resolve, reject) => { const id = ++seq; waiting.set(id, { resolve, reject }); worker.postMessage({ id, op, args }); }));

// ---- words
const STATUS = {
  "cited": ["s-ok", "Clause fits the reason", "The clause they cite deals with the reason they give. That does not make the refusal right: check what the clause asks for against your own papers."],
  "cited, but it is about something else": ["s-bad", "Clause is about something else", "The clause they cite deals with a different matter. Another clause of your policy is closer to their reason. You can ask them to explain how their clause applies."],
  "cited, not in your policy": ["s-bad", "Clause is not in your policy", "Your policy has no clause with this number. You can ask them which clause of your policy they mean."],
  "no clause given": ["s-warn", "No clause given", "The letter does not name any clause of your policy. You can ask them to name the clause they rely on."],
  "cited, reason not found": ["s-plain", "Could not match", "The tool could not match their reason to one clause, so it does not say whether the cited clause fits. Read the clause yourself."],
};
const KIND = { cited: "cites the right clause", none: "names no clause", not_in_policy: "cites a clause that is not in the policy", wrong_clause: "cites a clause about something else", no_reason: "gives no reason" };
const STEP = (system, n) => system.startsWith("You read") ? (n ? "Point again, among the lines that are left" : "Point at the lines") : system.startsWith("Sort one line") ? "Check: is this line a reason?" : system.startsWith("You match") ? "Match the reason to one clause of the policy" : "Question";

// ---- data
const data = {};
async function load() {
  const [index, letters, keys, source] = await Promise.all([json("demo/runs/index.json"), json("data/blind2_letters.json"), json("data/blind2_key.json"), json("data/blind2_source.json")]);
  Object.assign(data, { index, letters: Object.fromEntries(letters.map((l) => [l.id, l])), keys: Object.fromEntries(keys.map((k) => [k.id, k])), policies: source.policies, runs: {} });
  for (const p of Object.values(data.policies)) p.topics = {};
  const rec = $("[data-recorded]"); if (rec) rec.textContent = day(index.meta.recorded);
}
const run = async (id) => data.runs[id] ??= await json(`demo/runs/${id}.json`);
let tested = null; const testedRows = () => tested ??= json("results/blind2.json");

// ---- the letter
function letterHTML(view, page, masked) {
  const marks = view.marks || {}; const byLabel = {};
  for (const [what, label] of Object.entries(marks)) if (what !== "letter_date") (byLabel[label] ??= []).push(what);
  const chosenDate = marks.letter_date && view.dates[marks.letter_date];
  const dates = Object.values(view.dates), cites = Object.values(view.cites);
  const parts = [...dates.map((d) => ["d", d]), ...cites.map((c) => ["c", c])].sort((a, b) => b[1].length - a[1].length);
  const pattern = parts.length ? new RegExp(parts.map(([, s]) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|"), "g") : null;
  const NAMES = { reason: "reason", documents: "papers", cited: "clause cited" };
  return view.lines.map(([label, plain, hidden]) => {
    let text = esc(masked ? hidden : plain);
    if (pattern) text = text.replace(pattern, (m) => { const kind = dates.includes(m) ? "d" : "c"; return `<span class="${kind}${kind === "d" && m === chosenDate ? " chosen" : ""}">${m}</span>`; });
    if (masked) text = text.replace(/\[(PERSON|CLAIM|POLICY|PHONE|EMAIL|ID|NAME) \d+\]/g, '<span class="token">$&</span>');
    const what = byLabel[label] || [];
    const tags = what.map((w) => `<span class="tag">${NAMES[w]}</span>`).join("");
    return `<li id="line-${label}" class="${what.join(" ")}"><span class="n">${label}</span><span class="t">${text}${tags}</span></li>`;
  }).join("");
}
function flash(label, scope = document) {
  const li = $(`#line-${CSS.escape(label)}`, scope); if (!li) return;
  li.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" });
  li.classList.add("flash"); setTimeout(() => li.classList.remove("flash"), 1400);
}
const srcButton = (label, words) => label ? `<button type="button" class="src" data-line="${label}">${ARROW}Line ${label} · ${words}</button>` : "";

// ---- the reading
function readingHTML({ page, view, policy, title, sub }) {
  const m = view.marks || {};
  const [cls0, label0] = STATUS[page.status];
  const out = [`<h2>${esc(title)}</h2><p class="sub">${esc(sub)}</p><p class="glance"><span class="status ${cls0}">${label0}</span><span>Last safe day: <b>${page.safe_date ? day(page.safe_date) : "not shown"}</b></span></p>`];
  out.push(`<section class="part"><h3>Why they said no</h3>${page.reason
    ? `<blockquote class="quote"><mark>${esc(page.reason)}</mark></blockquote>${srcButton(m.reason, "copied word for word")}`
    : `<p class="quote">The letter gives no concrete reason.</p><p class="note">It only says that the claim is not payable. You can ask the insurer, in writing, for the specific reason.</p>`}</section>`);
  const [cls, label, say] = STATUS[page.status];
  const clauses = policy.clauses; const cited = page.cited; const own = view.cited_clause;
  const cards = [];
  if (cited) cards.push(`<div class="clause"><p class="who">They cite <b>${esc(cited)}</b>${m.cited ? ` (line ${m.cited})` : ""}${own && own === page.clause ? ", which is also the clause closest to their reason" : ""}</p><p>${own ? esc(clauses[own]) : "Your policy has no clause with this number."}</p></div>`);
  if (page.clause && page.clause !== own) cards.push(`<div class="clause"><p class="who">Closest to their reason, chosen by the model: <b>${esc(page.clause)}</b></p><p>${esc(page.clause_text)}</p></div>`);
  out.push(`<section class="part"><h3>Does the clause fit the reason?</h3><span class="status ${cls}">${label}</span><p class="status-say">${say}</p>${cards.length ? `<div class="clauses">${cards.join("")}</div>` : ""}<p class="note">Clause texts are copied from the policy. No plain-language explanation is shown for this policy, because a person has not reviewed one yet.</p></section>`);
  out.push(`<section class="part"><h3>Last safe day to complain to the Insurance Ombudsman</h3>${page.safe_date
    ? `<p class="date">${day(page.safe_date)}</p><p class="date-how">The letter is dated ${day(page.letter_date)}. The rule gives one year; this page takes one day off, so you are never late. Counted by code, not by the model (<a href="https://github.com/lutimize/second-reading/blob/main/second_reading/rules.py">rules.py</a>).</p>`
    : `<p class="date">No date shown</p><p class="date-how">The code could not be sure which date the letter was written on, so it shows none instead of guessing. Find the earliest date printed on the letter (or, if there is none, the day it reached you), count one year from that date, and do not wait.</p>`}</section>`);
  if (page.documents) out.push(`<section class="part"><h3>Papers they still ask for</h3><blockquote class="quote">${esc(page.documents)}</blockquote>${srcButton(m.documents, "copied word for word")}</section>`);
  out.push(`<section class="part"><h3>What you can do next</h3><ol class="steps">
    <li>Write to the insurer's grievance officer. Say which part you disagree with, attach your papers, and keep a copy with the date you sent it.</li>
    <li>If they reject it, do not answer within one month, or the answer does not satisfy you, you can complain to the <a href="https://www.cioins.co.in/">Insurance Ombudsman</a>. It costs nothing.</li>
    <li>Do it before the last safe day above. You decide whether to go on; this page does not say who is right.</li></ol></section>`);
  return out.join("");
}

// ---- test letters
const PICKS = [
  ["Clause fits", (r) => r.kind === "cited" && r.reason_ok && r.status_ok],
  ["Clause about something else", (r) => r.kind === "wrong_clause" && r.reason_ok && r.status_ok],
  ["Clause not in the policy", (r) => r.kind === "not_in_policy" && r.reason_ok && r.status_ok],
  ["No clause given", (r) => r.kind === "none" && r.reason_ok && r.status_ok && r.date_ok],
  ["No reason given", (r) => r.kind === "no_reason" && r.reason_ok && r.status_ok],
  ["Where it fails: a table", (r) => r.table && !r.reason_ok],
];
let current = null, masked = false;

async function show(id, push = true) {
  current = id;
  const r = await run(id); const L = data.letters[id]; const policy = data.policies[r.policy];
  document.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.id === id)));
  $("[data-all]").value = id;
  if (push && location.hash !== `#${id}`) history.replaceState(null, "", `#${id}`);
  $("[data-reading]").innerHTML = readingHTML({ page: r.page, view: r.view, policy, title: `Second reading of letter ${id}`, sub: `Policy: ${policy.name}` });
  const row = data.index.letters.find((x) => x.id === id);
  const wrong = [["reason sentence", row.reason_ok], ["result", row.status_ok], ["closest clause", row.clause_ok], ["last safe day", row.date_ok]].filter(([, ok]) => !ok).map(([w]) => w);
  const notes = [];
  if (wrong.length) notes.push(`In the blind test the answer key marked part of this reading wrong: ${wrong.join(", ")}. The tool's page is shown as it came out.`);
  if (!row.same) notes.push(`Run again on ${day(data.index.meta.recorded)}, the model answered differently from the blind test, so this page differs from it. See "How this page was made".`);
  if (notes.length) $(".glance").insertAdjacentHTML("afterend", notes.map((n) => `<p class="flag">${esc(n)}</p>`).join(""));
  drawLetter(r.view);
  drawKey(id, r);
  drawCalls(r);
  verify(id, r, L, policy);
}
function drawLetter(view) { $("[data-letter]").innerHTML = letterHTML(view, null, masked); }

async function drawKey(id, r) {
  const k = data.keys[id]; const row = (await testedRows()).rows.find((x) => x.id === id);
  if (current !== id) return;
  const rw = (ok) => ok ? '<span class="right">right</span>' : '<span class="wrong">wrong</span>';
  $("[data-key]").innerHTML = `<p>This letter is from the second blind test. In that test (run once, 14 December 2026, <a href="https://github.com/lutimize/second-reading/blob/main/results/blind2.json">results/blind2.json</a>) the answer key and the tool's page compared like this:</p>
  <table class="key"><tbody>
    <tr><th scope="row">The letter, by the answer key</th><td>It ${KIND[k.kind]}${k.true_clause ? `; the clause that fits is <b>${esc(k.true_clause)}</b>` : ""}.</td></tr>
    <tr><th scope="row">Reason sentence</th><td>${rw(row.reason_ok)}${row.reason_ok || !k.reason ? "" : `. The key's reason: <i>${esc(k.reason)}</i>`}</td></tr>
    <tr><th scope="row">Result (one of five)</th><td>${rw(row.status_ok)}${row.status_ok ? "" : `. The key expects: ${esc(row.want.status)}`}</td></tr>
    <tr><th scope="row">Closest clause</th><td>${rw(row.clause_ok)}</td></tr>
    <tr><th scope="row">Last safe day</th><td>${rw(row.date_ok)}</td></tr>
  </tbody></table>`;
}

function drawCalls(r) {
  let reads = 0;
  $("[data-calls]").innerHTML = `<p class="note">Each answer below is the model's whole output for one question. Code then copies the words of the line it points at. The <code>why</code> and <code>about</code> fields are the model's own working notes; they are never shown as part of the reading.</p>` + r.calls.map((c, i) => {
    const title = STEP(c.system, c.system.startsWith("You read") ? reads++ : 0);
    return `<div class="call"><h4>${i + 1}. ${title}</h4><p>Answer, recorded ${day(data.index.meta.recorded)}:</p><pre>${esc(JSON.stringify(c.answer, null, 1))}</pre>
    <details><summary>Show the question</summary><pre>${esc(c.system + "\n\n" + c.user)}</pre></details></div>`;
  }).join("");
}

async function verify(id, r, L, policy) {
  const box = $("[data-check]"), text = $("[data-check-text]");
  box.className = "check wait"; text.textContent = "Running the tool's code again in your browser…";
  try {
    const answers = Object.fromEntries(r.calls.map((c) => [c.key, c.answer]));
    const [again, rows] = await Promise.all([py("replay", { letter: L.text, policy, names: r.names, answers }), testedRows()]);
    if (current !== id) return;
    const blind = rows.rows.find((x) => x.id === id).page;
    const n = r.calls.length;
    const sameRun = same(again.page, r.page) && same(again.view, r.view);
    if (!sameRun) { box.className = "check diff"; text.textContent = "Your browser re-ran the code and got a different page from the recording. Please report this."; return; }
    if (same(again.page, blind)) {
      box.className = "check same";
      text.innerHTML = `Your browser just ran the tool's Python code on this letter. It asked the model the same ${n} questions as the recording, word for word, and with the ${n} recorded answers it built the same page as the blind test (<a href="https://github.com/lutimize/second-reading/blob/main/results/blind2.json">results/blind2.json</a>).`;
    } else {
      const diff = Object.keys(blind).filter((k) => !same(blind[k], again.page[k]));
      box.className = "check diff";
      text.innerHTML = `Your browser ran the tool's code again with the ${n} recorded answers and got the recorded page. But this recording is <b>not</b> the same as the blind test: when the model was run again on ${day(data.index.meta.recorded)}, it answered differently. Different here: ${diff.map((k) => `<code>${esc(k)}</code> is now ${esc(JSON.stringify(again.page[k]))}, in the blind test ${esc(JSON.stringify(blind[k]))}`).join("; ")}. The table below is the blind test.`;
    }
  } catch (e) {
    if (current !== id) return;
    box.className = "check diff"; text.textContent = `Python could not run in this browser (${e.message}). The page above is the recorded one.`;
  }
}

function setupTest() {
  const rows = data.index.letters;
  for (const row of rows) row.table = data.letters[row.id].text.includes(" | ");
  const chips = $("[data-chips]");
  for (const [name, test] of PICKS) {
    const row = rows.find((r) => r.same && test(r)); if (!row) continue;  // only letters whose recording equals the blind test
    const b = document.createElement("button");
    b.type = "button"; b.className = "chip"; b.dataset.id = row.id; b.setAttribute("aria-pressed", "false");
    b.innerHTML = `${esc(name)}<small>${row.id}</small>`;
    b.addEventListener("click", () => { show(row.id); $("#result").focus({ preventScroll: true }); });
    chips.append(b);
  }
  const sel = $("[data-all]");
  sel.innerHTML = rows.map((r) => `<option value="${r.id}">${r.id}: ${KIND[r.kind]}${r.reason_ok && r.status_ok && r.date_ok ? "" : " (tool partly wrong)"}${r.same ? "" : " (re-run differs)"}</option>`).join("");
  sel.addEventListener("change", () => show(sel.value));
  $("[data-masked]").addEventListener("change", (e) => { masked = e.target.checked; drawLetter(data.runs[current].view); });
  document.addEventListener("click", (e) => { const b = e.target.closest(".src"); if (b) flash(b.dataset.line, b.closest("[role=tabpanel]")); });
  const hash = location.hash.slice(1);
  show(data.letters[hash] ? hash : chips.firstElementChild?.dataset.id || rows[0].id, false);
}

// ---- own letter
function setupOwn() {
  const tabs = [$("#tab-test"), $("#tab-own")];
  const pick = (t) => { for (const x of tabs) { const on = x === t; x.setAttribute("aria-selected", String(on)); x.tabIndex = on ? 0 : -1; $(`#${x.getAttribute("aria-controls")}`).hidden = !on; } };
  tabs.forEach((t, i) => { t.addEventListener("click", () => pick(t)); t.addEventListener("keydown", (e) => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { const n = tabs[(i + 1) % 2]; pick(n); n.focus(); } }); });
  const sel = $("[data-policy]");
  sel.innerHTML = Object.entries(data.policies).map(([k, p]) => `<option value="${k}">${esc(p.name)}</option>`).join("") + '<option value="">I do not have my policy</option>';
  $("[data-example]").addEventListener("click", () => {
    const L = data.letters["blind2-001"]; $("#own-text").value = L.text; sel.value = L.policy; $("#own-names").value = data.keys["blind2-001"].private[0];
  });
  const input = () => ({ letter: $("#own-text").value, policy: sel.value ? data.policies[sel.value] : null, names: $("#own-names").value.split(",").map((s) => s.trim()).filter(Boolean) });
  const out = $("[data-own]");
  $("[data-run]").addEventListener("click", async (e) => {
    const a = input(); if (!a.letter.trim()) { out.innerHTML = '<p class="error">Paste the text of a letter first.</p>'; return; }
    e.target.disabled = true; out.innerHTML = '<p class="empty">Loading Python in your browser (about 10 MB, once)…</p>';
    try { drawOwn(await py("code_only", a), a); } catch (err) { out.innerHTML = `<p class="error">Python could not run in this browser: ${esc(err.message)}</p>`; }
    e.target.disabled = false;
  });
  $("[data-live]").addEventListener("click", async (e) => {
    const a = input(); const url = $("#local-url").value.trim();
    if (!a.letter.trim() || !a.policy) { out.innerHTML = '<p class="error">Paste a letter and choose a policy first. Without a policy there is nothing to match the reason to.</p>'; out.scrollIntoView({ block: "start" }); return; }
    e.target.disabled = true; out.innerHTML = `<p class="empty">Asking the model at ${esc(url)}. This takes 10 to 20 seconds…</p>`; out.scrollIntoView({ block: "start" });
    try {
      const r = await py("live", { ...a, url });
      out.innerHTML = `<article class="reading">${readingHTML({ page: r.page, view: r.view, policy: a.policy, title: "Second reading of your letter", sub: `Read just now by the model at ${url}, not recorded.` })}</article><ol class="letter">${letterHTML(r.view, r.page, false)}</ol>`;
    } catch (err) { out.innerHTML = `<p class="error">Could not get an answer from ${esc(url)} (${esc(err.message)}). Check that llama-server is running there, and allow this page to reach it if the browser asks.</p>`; }
    e.target.disabled = false;
  });
  $("[data-photo]").addEventListener("change", async (e) => {
    const file = e.target.files[0]; if (!file) return;
    const status = $("[data-photo-status]");
    status.textContent = "Reading the photo in this browser (the first time loads about 15 MB)…";
    try {
      const mod = await import("https://cdn.jsdelivr.net/npm/tesseract.js@7.0.0/dist/tesseract.esm.min.js");
      const createWorker = mod.createWorker || mod.default.createWorker;
      const ocr = await createWorker("eng"); const { data: { text } } = await ocr.recognize(file); await ocr.terminate();
      $("#own-text").value = text.trim();
      status.textContent = "Done. This text was read by OCR and may have mistakes: check every word, above all the dates and clause numbers, then press Read the letter.";
    } catch (err) { status.textContent = `The photo could not be read here (${err.message}). You can type the letter instead.`; }
    e.target.value = "";
  });
}

function drawOwn(r, a) {
  const facts = [];
  facts.push(r.safe_date
    ? `<section class="part"><h3>Last safe day to complain to the Insurance Ombudsman</h3><p class="date">${day(r.safe_date)}</p><p class="date-how">Code found only one date that passes its checks for the date of the letter: ${day(r.letter_date)}. One year, one day early. No model was needed for this.</p></section>`
    : `<section class="part"><h3>Last safe day</h3><p class="quote">${r.candidates.length ? "Code alone cannot tell which date the letter was written on." : "Code found no readable date."}</p><p class="note">${r.candidates.length ? `It found ${r.candidates.length} date${r.candidates.length > 1 ? "s" : ""} (${r.candidates.map(esc).join(", ")}). The full tool asks the model to point at the letter date, then checks the answer in code, and shows no date when the check fails.` : "Find the earliest date printed on the letter (or, if there is none, the day it reached you), count one year from that date, and do not wait."}</p></section>`);
  facts.push(`<section class="part"><h3>Clause numbers in the letter</h3>${r.cites.length ? `<ul class="steps">${r.cites.map((c) => `<li><b>${esc(c.cited)}</b>: ${c.in_policy === null ? "no policy chosen to check it against" : c.in_policy ? `in your policy (${esc(c.in_policy)})` : "<b>not</b> in your policy"}</li>`).join("")}</ul>` : '<p class="note">None found. The letter names no clause.</p>'}</section>`);
  facts.push(`<section class="part"><h3>Hidden before any model reads it</h3><p class="note">${r.view.hidden} name${r.view.hidden === 1 ? "" : "s"} and number${r.view.hidden === 1 ? "" : "s"}. Tick "Show what the model would see" next to the letter to see what a model would be given.</p></section>`);
  $("[data-own]").innerHTML = `<div class="facts">${facts.join("")}</div>
    <div class="cannot"><p><strong>Not done here: the reason and the clause match.</strong> They need the language model, which this page does not run on your letter. It does not guess them either.</p><p>To get them, run the model on your own computer and use "Advanced" below, or try a test letter, where the model's recorded answers are played back.</p></div>
    <div class="letter-head" style="margin-top:20px"><h2>Your letter, as the code cut it</h2><label class="switch"><input type="checkbox" data-own-masked> Show what the model would see</label></div>
    <ol class="letter" data-own-letter>${letterHTML(r.view, null, false)}</ol>`;
  $("[data-own-masked]").addEventListener("change", (e) => { $("[data-own-letter]").innerHTML = letterHTML(r.view, null, e.target.checked); });
}

// ---- numbers, read from the result files
async function numbers() {
  const [first, second, again] = await Promise.all([json("results/test.json"), testedRows(), json("results/stage4_rerun_blind2.json")]);
  const a = first.summary, b = second.summary;
  const rows = [["Sentences shown without a word-for-word quote", "0", "shown_without_quote"], ["Missing, wrong or invented clauses caught", "95% or more", "gaps_caught"],
    ["False alarms on letters that cite the right clause", "5% or less", "false_alarms"], ["Safe date equal to the hand calculation", "100%", "date_ok"],
    ["Reason sentence exactly right", "no target", "reason_ok"], ["Right clause found", "no target", "clause_ok"]];
  const f = (v) => typeof v === "number" ? String(v) : of(v);
  $("[data-numbers] tbody").innerHTML = rows.map(([name, target, k]) => `<tr><th scope="row">${name}</th><td>${target}</td><td>${f(a[k])}</td><td>${f(b[k])}</td></tr>`).join("");
  $("[data-compare]").textContent = `In the second test the same model without the checks found the right clause in ${of(b.alone_clause_ok)} letters and the right date in ${of(b.alone_date_ok)}. A keyword search found the right clause in ${of(b.kw_clause_ok)}.`;
  const c = again.summary;
  $("[data-rerun]").innerHTML = `Run again on ${day(c.recorded)} to record the answers for this page, the same model with the same settings gave the same page for ${of(c.same_page_as_blind2)} letters. A second run of the model is not always word for word the same. ${c.differs.length} letters came out worse (${c.differs.join(", ")}); this page shows them as they came out. The targets still held on that run: ${c.shown_without_quote} sentences without a quote, ${of(c.gaps_caught)} gaps caught, ${of(c.false_alarms)} false alarms, ${of(c.date_ok)} safe dates right. The reason sentence was right in ${of(c.reason_ok)} (<a href="https://github.com/lutimize/second-reading/blob/main/results/stage4_rerun_blind2.json">results/stage4_rerun_blind2.json</a>).`;
}

load().then(() => { setupTest(); setupOwn(); numbers(); }).catch((e) => {
  $("[data-reading]").innerHTML = `<p class="error">The demo could not load its data (${esc(e.message)}).</p>`;
});
