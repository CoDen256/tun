// ui/ui.js — vanilla JS, no build step (matches phonexa's plain HTML/JS
// pattern). There is no token to paste since unified-auth 4.5: the
// operator authenticates once at the gateway (Basic, username `operator`)
// and the browser attaches that credential to every same-origin request
// this page makes.

// Empty at the domain root (local dev); the mount prefix (e.g. "/smia")
// once reverse-proxied — set by app.py's ui_index() templating in
// index.html from the proxy's X-Forwarded-Prefix header (mirrors
// stabbur's ui.js exactly, D46).
const API_BASE = window.SMIA_PREFIX || "";

// One ready-to-send example body per kind, prefilled into the try-it form
// whenever the kind selector changes. /stt gets its own audio-upload/
// recording UI instead (see tryBodyAudio in index.html) — its request body
// is multipart audio, not JSON.
// One request vocabulary for every kind (provider-contract-unify D2c):
// `query` identifies and the optional `pos` hint orders without filtering.
// `/translations` names its languages `lang_from`/`lang_to`; `/definitions`
// and `/expressions` take `lang` only — the language of `query` — and
// refuse `lang_from`/`lang_to` (senses-and-expressions SE14).
const EXAMPLE_BODIES = {
  inflections: { query: "en bil", lang: "nb", pos: "substantiv" },
  ipa: { query: "hus", lang: "nb", pos: "substantiv" },
  tts: { query: "hus", lang: "nb", pos: "substantiv" },
  // `/translations` is machine translation only since definitions-split
  // DF1 — free text, one rendering, and no `pos` hint (it is refused).
  translations: { query: "jeg er sulten", lang_from: "nb", lang_to: "en" },
  // `/definitions` is the dictionary half: one candidate per entry, PoS and
  // gender, each holding its senses with their own examples (SE2).
  definitions: { query: "stille", lang: "nb", pos: "verb" },
  // `/expressions` (SE4): fixed expressions, idioms, related entries and
  // compounds printed for the word — suggestions for other notes.
  expressions: { query: "stille", lang: "nb", pos: "verb" },
  // `/links` is the one kind that takes no provider (tts-afterfixes TA13):
  // it answers for every link provider at once.
  links: { query: "hygge", lang: "nb" },
};

// The canonical PoS vocabulary, in smia/pos.py's order — what the "PoS
// hint" select offers after "— none —".
const CANONICAL_POS = [
  "substantiv", "verb", "adjektiv", "adverb", "preposisjon", "konjunksjon",
  "subjunksjon", "pronomen", "determinativ", "interjeksjon", "egennavn",
  "tallord", "uttrykk",
];

// Per-kind behaviour of the PoS select: `/translations` refuses a hint
// (disabled, with a note); `/links` and `/stt` take none (hidden). `/links`
// also takes no provider, so its Provider select is hidden too.
const KIND_POS = {
  translations: { refusesPos: true },
  links: { noPos: true, noProvider: true },
  stt: { noPos: true },
};

// The in-browser MediaRecorder result, when the operator records instead
// of uploading a file — takes priority over the file input on submit.
let recordedAudioBlob = null;
let mediaRecorder = null;

// Kept as a function returning {} rather than deleted at ~15 call sites, so
// any future header is one edit. The credential itself is the browser's.
function authHeaders() {
  return {};
}

// --- Speakers (tts-afterfixes TA3) ----------------------------------------
//
// dict.cc names its contributor and says nothing about dialect, so the
// assignment is the operator's. Changing the dropdown PUTs immediately and
// `/tts` carries the dialect on the next request — the mapping is joined on
// the way out, so nothing is re-fetched from the provider.
async function loadSpeakers() {
  const body = document.getElementById("speakers");
  if (!body) return;
  let data;
  try {
    const resp = await fetch(`${API_BASE}/speakers`, { headers: authHeaders() });
    data = await resp.json();
  } catch (e) {
    body.innerHTML = `<tr><td colspan="3" class="muted">Could not load speakers: ${e.message}</td></tr>`;
    return;
  }
  const speakers = (data && data.speakers) || [];
  const dialects = (data && data.dialects) || [];
  if (!speakers.length) {
    body.innerHTML = `<tr><td colspan="3" class="muted">No speakers heard yet — run a /tts lookup that returns a named voice.</td></tr>`;
    return;
  }
  body.innerHTML = "";
  for (const row of speakers) {
    const tr = document.createElement("tr");
    const provider = document.createElement("td");
    provider.textContent = row.provider;
    const speaker = document.createElement("td");
    speaker.textContent = row.speaker;
    const cell = document.createElement("td");
    const select = document.createElement("select");
    const unset = document.createElement("option");
    unset.value = "";
    unset.textContent = "— unassigned —";
    select.appendChild(unset);
    for (const name of dialects) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      select.appendChild(option);
    }
    select.value = row.dialect || "";
    const note = document.createElement("span");
    note.className = "muted";
    // A dropdown that keeps the value the server refused is the
    // failure-reports-success shape this whole package is checked against:
    // the operator would read "assigned" while /tts still carries no
    // dialect. So a failed PUT puts the old value back and says why.
    // Debounced, and the select is never disabled: a native select fires
    // `change` on every arrow-key step, so saving each one would write the
    // options the operator merely passed through — and disabling it
    // mid-keystroke stole the focus that was still moving.
    let saveTimer = null;
    let saveSeq = 0;
    select.addEventListener("change", () => {
      const previous = row.dialect || "";
      note.textContent = "…";
      clearTimeout(saveTimer);
      const seq = ++saveSeq;
      saveTimer = setTimeout(() => save(seq, previous), 400);
    });

    async function save(seq, previous) {
      const wanted = select.value;
      try {
        const resp = await fetch(
          `${API_BASE}/speakers/${encodeURIComponent(row.provider)}/${encodeURIComponent(row.speaker)}`,
          {
            method: "PUT",
            headers: { ...authHeaders(), "Content-Type": "application/json" },
            body: JSON.stringify({ dialect: wanted || null }),
          },
        );
        if (seq !== saveSeq) return;  // a later change already won
        if (!resp.ok) {
          let detail = `HTTP ${resp.status}`;
          try {
            const body = await resp.json();
            if (body && body.error) detail = body.error;
          } catch (e) { /* not JSON — the status is all there is */ }
          select.value = previous;
          note.textContent = ` not saved: ${detail}`;
        } else {
          row.dialect = wanted || null;
          note.textContent = " saved";
        }
      } catch (e) {
        if (seq !== saveSeq) return;
        select.value = previous;
        note.textContent = ` not saved: ${e.message}`;
      }
    }
    cell.append(select, note);
    tr.append(provider, speaker, cell);
    body.appendChild(tr);
  }
}

async function refreshAll() {
  const [providersResp, healthResp] = await Promise.all([
    fetch(`${API_BASE}/providers`, { headers: authHeaders() }),
    fetch(`${API_BASE}/health`, { headers: authHeaders() }),
  ]);
  const providers = await providersResp.json();
  const healthRows = await healthResp.json();

  // A bad/expired token (or any other non-2xx) returns {"error": "..."},
  // not the {kind: [provider, ...]} shape renderCatalog/health expect —
  // rendering that unchecked throws (names.join on a string) and takes
  // down the rest of refreshAll with it, including the try-it form's
  // provider list. Surface it plainly instead.
  if (!providersResp.ok || !healthResp.ok) {
    document.getElementById("catalog").innerHTML =
      `<tr><td colspan="2" class="bad">${providers.error || healthRows.error || "request failed"}</td></tr>`;
    document.getElementById("health").innerHTML = "";
    return;
  }

  renderCatalog(providers);
  renderHealth(healthRows);
  populateTryItSelectors(providers);
}

function renderCatalog(providers) {
  const el = document.getElementById("catalog");
  const countsByKind = providers.counts || {};
  el.innerHTML = Object.entries(providers)
    .filter(([kind]) => kind !== "counts")
    .map(([kind, names]) => {
      const counts = countsByKind[kind] || {};
      const cells = names.map((name) => {
        // Only table-backed providers carry a count (registry.py's `count`
        // source is opt-in per provider) — live/API/manual-link providers
        // have no entry here at all and render plainly, same as before.
        if (!(name in counts)) return name;
        const count = counts[name];
        return count === 0
          ? `<span class="provider-empty" title="configured but not yet imported">${name} (0)</span>`
          : `${name} (${count})`;
      });
      return `<tr><td>${kind}</td><td>${cells.join(", ") || "<span class=muted>none configured</span>"}</td></tr>`;
    })
    .join("");
}

function renderHealth(rows) {
  const el = document.getElementById("health");
  if (!rows.length) {
    el.innerHTML = `<tr><td colspan="6" class="muted">No requests yet</td></tr>`;
    return;
  }
  el.innerHTML = rows
    .map((r) => {
      const total = r.requestsCount || 1;
      const hitRate = ((r.hitCount / total) * 100).toFixed(0);
      const lastFail = r.lastFailureAt
        ? `<span class="bad" title="${r.lastFailureMessage || ""}">${r.lastFailureAt}</span>`
        : `<span class="muted">—</span>`;
      return `<tr>
        <td>${r.kind}</td><td>${r.provider}</td>
        <td>${r.requestsCount}</td><td>${hitRate}% (${r.hitCount}/${r.requestsCount})</td>
        <td class="ok">${r.lastSuccessAt || "—"}</td>
        <td>${lastFail}</td>
      </tr>`;
    })
    .join("");
}

// Rebuilds the kind/provider <option> lists from the current catalog
// without losing whatever the operator already had selected — refreshAll()
// runs after every try-it submission, and resetting the selectors each
// time made every submission feel like it forgot what you'd just picked.
function populateTryItSelectors(providers) {
  initPosSelect();
  const kindSel = document.getElementById("tryKind");
  const prevKind = kindSel.value;
  const firstLoad = !kindSel.dataset.initialized;
  kindSel.dataset.initialized = "1";

  const kinds = Object.keys(providers).filter((k) => k !== "counts");
  kindSel.innerHTML = kinds.map((k) => `<option value="${k}">${k}</option>`).join("");
  if (kinds.includes(prevKind)) kindSel.value = prevKind;

  updateProviderSelector(providers);
  kindSel.onchange = () => {
    updateProviderSelector(providers);
    prefillBody(kindSel.value);
  };

  if (firstLoad) prefillBody(kindSel.value);
}

function updateProviderSelector(providers) {
  const kind = document.getElementById("tryKind").value;
  const provSel = document.getElementById("tryProvider");
  const prevProvider = provSel.value;
  const available = providers[kind] || [];
  provSel.innerHTML = available.map((p) => `<option value="${p}">${p}</option>`).join("");
  if (available.includes(prevProvider)) provSel.value = prevProvider;
}

function prefillBody(kind) {
  const isAudio = kind === "stt";
  const cfg = KIND_POS[kind] || {};
  document.getElementById("tryBodyJson").style.display = isAudio ? "none" : "block";
  document.getElementById("tryBodyAudio").style.display = isAudio ? "block" : "none";
  document.getElementById("tryProviderWrap").style.display = cfg.noProvider ? "none" : "";
  document.getElementById("tryPosWrap").style.display = cfg.noPos ? "none" : "";
  const posSel = document.getElementById("tryPos");
  const posNote = document.getElementById("tryPosNote");
  posSel.disabled = !!cfg.refusesPos;
  posNote.textContent = cfg.refusesPos ? "translations refuses a pos hint" : "";
  posNote.style.display = cfg.refusesPos ? "" : "none";
  showPosWarn("");
  if (!isAudio) {
    const example = EXAMPLE_BODIES[kind] || {};
    document.getElementById("tryBody").value = JSON.stringify(example, null, 2);
    posSel.value = example.pos || "";
  } else {
    posSel.value = "";
  }
}

// ── try-it PoS hint: two-way sync with the JSON body ────────────────────
// (senses-and-expressions, mockups/smia-tryit-pos.html)

function initPosSelect() {
  const posSel = document.getElementById("tryPos");
  if (posSel.options.length) return;
  posSel.innerHTML = [`<option value="">— none —</option>`]
    .concat(CANONICAL_POS.map((p) => `<option value="${p}">${p}</option>`))
    .join("");
  posSel.addEventListener("change", syncPosToBody);
  document.getElementById("tryBody").addEventListener("input", syncPosFromBody);
}

function showPosWarn(text) {
  const warn = document.getElementById("tryPosWarn");
  warn.textContent = text || "";
  warn.style.display = text ? "" : "none";
}

// Rebuild the object with "pos" placed right after "query"/"lang" (the
// last of them present), or removed when `value` is "".
function withPos(obj, value) {
  const keys = Object.keys(obj).filter((k) => k !== "pos");
  const out = {};
  let placed = false;
  let anchor = -1;
  keys.forEach((k, i) => { if (k === "query" || k === "lang") anchor = i; });
  if (anchor === -1 && value) { out.pos = value; placed = true; }
  keys.forEach((k, i) => {
    out[k] = obj[k];
    if (i === anchor && value) { out.pos = value; placed = true; }
  });
  if (value && !placed) out.pos = value;
  return out;
}

function parsedBody() {
  let parsed;
  try { parsed = JSON.parse(document.getElementById("tryBody").value); } catch (e) { return null; }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return null;
  return parsed;
}

// textarea -> select. An unparseable body leaves the select as it is.
function syncPosFromBody() {
  const parsed = parsedBody();
  if (!parsed) return;
  const posSel = document.getElementById("tryPos");
  const cfg = KIND_POS[document.getElementById("tryKind").value] || {};
  if (!("pos" in parsed)) { posSel.value = ""; showPosWarn(""); return; }
  const v = parsed.pos;
  if (cfg.refusesPos) {
    posSel.value = "";
    showPosWarn("translations refuses a pos hint — the server will reject it");
    return;
  }
  if (typeof v === "string" && CANONICAL_POS.includes(v)) {
    posSel.value = v;
    showPosWarn("");
  } else {
    posSel.value = "";
    showPosWarn(`"${typeof v === "string" ? v : JSON.stringify(v)}" is not a canonical PoS — the server will reject it`);
  }
}

// select -> textarea
function syncPosToBody() {
  const parsed = parsedBody();
  if (!parsed) return;
  const value = document.getElementById("tryPos").value;
  document.getElementById("tryBody").value = JSON.stringify(withPos(parsed, value), null, 2);
  showPosWarn("");
}

// ── /stt: file upload or in-browser microphone recording ────────────────

async function toggleRecording() {
  const btn = document.getElementById("tryRecordBtn");
  const status = document.getElementById("tryRecordStatus");

  if (mediaRecorder && mediaRecorder.state === "recording") {
    mediaRecorder.stop();
    return;
  }

  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (e) {
    status.textContent = `Microphone access failed: ${e.message}`;
    return;
  }

  const chunks = [];
  mediaRecorder = new MediaRecorder(stream);
  mediaRecorder.ondataavailable = (e) => chunks.push(e.data);
  mediaRecorder.onstop = () => {
    stream.getTracks().forEach((t) => t.stop());
    recordedAudioBlob = new Blob(chunks, { type: mediaRecorder.mimeType || "audio/webm" });
    document.getElementById("tryAudioFile").value = ""; // recording takes priority
    const preview = document.getElementById("tryAudioPreview");
    preview.src = URL.createObjectURL(recordedAudioBlob);
    preview.style.display = "block";
    btn.textContent = "● Record from microphone";
    btn.classList.remove("recording");
    status.textContent = "Recorded — ready to send";
  };

  mediaRecorder.start();
  btn.textContent = "■ Stop recording";
  btn.classList.add("recording");
  status.textContent = "Recording…";
}

document.getElementById("tryAudioFile")?.addEventListener("change", (e) => {
  recordedAudioBlob = null; // an explicit file pick overrides any earlier recording
  const file = e.target.files[0];
  if (!file) return;
  const preview = document.getElementById("tryAudioPreview");
  preview.src = URL.createObjectURL(file);
  preview.style.display = "block";
  document.getElementById("tryRecordStatus").textContent = "";
});

// ── /tts: inline play controls in the try-it result (smia-ui-tts-polish) ─
//
// The tts result is the same pretty-printed JSON, rendered one <div> per
// line. Every line carrying a `"sha256": "<64 hex>"` gets a control in a
// left gutter. The control is an empty element whose glyph is drawn by CSS
// ::before (and user-select:none), so selecting/copying the result yields
// clean JSON. States: loading (fetching GET /tts/{sha256}) → ready ▶ →
// playing ■ with a progress bar under the line → ready; a failed fetch
// shows ⚠ with the HTTP status and URL as its tooltip and cannot be played.
// At most one candidate plays at a time.

const escHtml = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

function highlightJsonLine(line) {
  return escHtml(line)
    .replace(/^(\s*)("[^"]*")(:)/, '$1<span class="k">$2</span>$3')
    .replace(/(: )("(?:[^"\\]|\\.)*")/, '$1<span class="s">$2</span>')
    .replace(/(: )(true|false|null|-?\d[\d.eE+-]*)/, '$1<span class="n">$2</span>');
}

// Bumped on every new submission so late audio fetches from an earlier
// result never touch the current one.
let ttsRenderToken = 0;
let ttsObjectUrls = [];
let ttsPlaying = null; // { ln, btn, audio, prog, raf }

function stopTtsPlayback() {
  if (!ttsPlaying) return;
  const p = ttsPlaying;
  ttsPlaying = null;
  cancelAnimationFrame(p.raf);
  p.audio.onended = null;
  p.audio.pause();
  p.audio.currentTime = 0;
  p.btn.classList.remove("playing");
  p.btn.setAttribute("aria-label", "play candidate");
  p.ln.classList.remove("playing");
  p.prog.style.width = "0";
}

// Returns the new render token: the caller owns the result area until a
// later submission bumps it again.
function resetTryResult() {
  stopTtsPlayback();
  const token = ++ttsRenderToken;
  ttsObjectUrls.forEach((u) => URL.revokeObjectURL(u));
  ttsObjectUrls = [];
  hideTip();
  const el = document.getElementById("tryResult");
  el.classList.remove("lines");
  el.textContent = "";
  return token;
}

// `tts-afterfixes` TA8: a SUPERSET candidate carries `audio: true` and no
// `sha256` — smia listed it without downloading anything. The bytes are one
// `POST /tts` away, with that candidate's own `transcript` as the query, so
// the control on such a line resolves first and plays second. Nothing is
// fetched until it is clicked; that is the whole point of the audio-less
// shape, and eagerly resolving them here would undo it.
let ttsListed = [];   // the request context the resolve call needs

function renderTtsResult(status, data, token) {
  const el = document.getElementById("tryResult");
  el.classList.add("lines");
  // The Nth `"audio": true` LINE is the Nth listed candidate, because
  // JSON.stringify preserves array order — which is how a control finds the
  // transcript it has to ask for (they are different lines of one object).
  const candidates = (data && data.candidates) || [];
  ttsListed = candidates.filter((c) => c && c.audio === true && !c.sha256)
    .map((c) => c.transcript || "");
  let listedSeen = 0;
  const lines = [`HTTP ${status}`, ...JSON.stringify(data, null, 2).split("\n")];
  el.innerHTML = lines
    .map((l, i) => {
      const m = l.match(/"sha256": "([0-9a-f]{64})"/);
      if (!m && /"audio": true/.test(l) && listedSeen < ttsListed.length) {
        const idx = listedSeen++;
        const label = `load and play ${ttsListed[idx]}`;
        return `<div class="ln sha listed" data-listed="${idx}"><span class="play listed" role="button" tabindex="0" aria-label="${escHtml(label)}" title="${escHtml(label)}"></span>${highlightJsonLine(l)}<span class="prog"></span></div>`;
      }
      if (!m) return `<div class="ln${i === 0 ? " status" : ""}">${i === 0 ? escHtml(l) : highlightJsonLine(l)}</div>`;
      return `<div class="ln sha" data-sha="${m[1]}"><span class="play loading" role="button" tabindex="-1" aria-label="loading audio"></span>${highlightJsonLine(l)}<span class="prog"></span></div>`;
    })
    .join("");

  el.querySelectorAll(".ln.sha:not(.listed)").forEach(async (ln) => {
    const btn = ln.querySelector(".play");
    const url = `${API_BASE}/tts/${ln.dataset.sha}`;
    let errorText = null;
    let objectUrl = null;
    try {
      const resp = await fetch(url, { headers: authHeaders() });
      if (!resp.ok) errorText = `${resp.status} from ${url}`;
      else objectUrl = URL.createObjectURL(await resp.blob());
    } catch (e) {
      errorText = `request failed (${e.message}) for ${url}`;
    }
    if (token !== ttsRenderToken) {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      return;
    }
    btn.classList.remove("loading");
    btn.tabIndex = 0;
    if (errorText) {
      btn.classList.add("error");
      btn.title = errorText;
      btn.setAttribute("aria-label", errorText);
      return;
    }
    ttsObjectUrls.push(objectUrl);
    btn.dataset.src = objectUrl;
    btn.setAttribute("aria-label", "play candidate");
  });
}

function playTtsLine(ln) {
  const btn = ln.querySelector(".play");
  const prog = ln.querySelector(".prog");
  const audio = new Audio(btn.dataset.src);
  const p = { ln, btn, audio, prog, raf: 0 };
  audio.onended = () => { if (ttsPlaying === p) stopTtsPlayback(); };
  btn.classList.add("playing");
  btn.setAttribute("aria-label", "stop");
  ln.classList.add("playing");
  const tick = () => {
    if (ttsPlaying !== p) return;
    const frac = audio.duration > 0 && isFinite(audio.duration)
      ? Math.min(1, audio.currentTime / audio.duration) : 0;
    prog.style.width = `calc((100% - 28px) * ${frac})`;
    p.raf = requestAnimationFrame(tick);
  };
  ttsPlaying = p;
  audio.play().catch((e) => {
    if (ttsPlaying !== p) return;
    stopTtsPlayback();
    btn.classList.add("error");
    btn.title = `playback failed: ${e.message}`;
    btn.setAttribute("aria-label", btn.title);
  });
  tick();
}

async function resolveListedLine(ln, btn) {
  // TA8's "the caller fetches one by calling POST /tts again with that
  // exact transcript". The provider and language come from the form, as
  // they did for the call that listed it.
  const transcript = ttsListed[Number(ln.dataset.listed)];
  const provider = document.getElementById("tryProvider").value;
  let lang = "nb";
  try {
    const body = JSON.parse(document.getElementById("tryBody").value || "{}");
    if (body.lang) lang = body.lang;
  } catch (e) { /* keep nb — the body is the operator's to break */ }

  const token = ttsRenderToken;
  btn.classList.add("loading");
  btn.classList.remove("listed");
  const fail = (text) => {
    if (token !== ttsRenderToken) return;
    btn.classList.remove("loading");
    btn.classList.add("error");
    btn.title = text;
    btn.setAttribute("aria-label", text);
  };
  try {
    const resp = await fetch(`${API_BASE}/tts`, {
      method: "POST",
      headers: { ...authHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify({ query: transcript, lang, provider }),
    });
    const body = await resp.json();
    if (!resp.ok) return fail(`${resp.status}: ${body && body.error ? body.error : "lookup failed"}`);
    // The exact candidate is the one that came back WITH bytes. A provider
    // may answer the transcript with several; the first with a sha256 is
    // the recording this line names.
    const hit = (body.candidates || []).find((c) => c && c.sha256);
    if (!hit) return fail(`no audio came back for ${transcript!== "" ? transcript : "this candidate"}`);
    const audioResp = await fetch(`${API_BASE}/tts/${hit.sha256}`, { headers: authHeaders() });
    if (!audioResp.ok) return fail(`${audioResp.status} fetching ${hit.sha256}`);
    const objectUrl = URL.createObjectURL(await audioResp.blob());
    if (token !== ttsRenderToken) { URL.revokeObjectURL(objectUrl); return; }
    ttsObjectUrls.push(objectUrl);
    btn.classList.remove("loading");
    ln.dataset.sha = hit.sha256;
    btn.dataset.src = objectUrl;
    btn.setAttribute("aria-label", "play candidate");
    btn.title = "";
    playTtsLine(ln);
  } catch (e) {
    fail(`request failed: ${e.message}`);
  }
}

function activateTtsControl(btn) {
  if (btn.classList.contains("loading") || btn.classList.contains("error")) return;
  const ln = btn.closest(".ln");
  if (btn.classList.contains("listed")) {
    stopTtsPlayback();
    resolveListedLine(ln, btn);
    return;
  }
  const wasThis = ttsPlaying && ttsPlaying.ln === ln;
  stopTtsPlayback();
  if (!wasThis) playTtsLine(ln);
}

// Error tooltip: hover on desktop, tap on touch (title= is set as well).
function showTip(btn) {
  const tip = document.getElementById("tip");
  const r = btn.getBoundingClientRect();
  tip.textContent = btn.title;
  tip.style.display = "block";
  tip.style.left = Math.max(16, Math.min(r.left, window.innerWidth - tip.offsetWidth - 16)) + "px";
  tip.style.top = (r.top - tip.offsetHeight - 6) + "px";
}

function hideTip() {
  const tip = document.getElementById("tip");
  if (tip) tip.style.display = "none";
}

function wireTryResult() {
  const result = document.getElementById("tryResult");
  result.addEventListener("click", (e) => {
    const btn = e.target.closest(".play");
    if (btn) activateTtsControl(btn);
  });
  result.addEventListener("keydown", (e) => {
    const btn = e.target.closest(".play");
    if (btn && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      activateTtsControl(btn);
    }
  });
  result.addEventListener("mouseover", (e) => {
    const b = e.target.closest(".play.error");
    if (b) showTip(b);
  });
  result.addEventListener("mouseout", (e) => {
    if (e.target.closest(".play.error")) hideTip();
  });
  result.addEventListener("touchstart", (e) => {
    const b = e.target.closest(".play.error");
    if (b) { showTip(b); setTimeout(hideTip, 2500); }
  }, { passive: true });
  result.addEventListener("focusin", (e) => {
    const b = e.target.closest(".play.error");
    if (b) showTip(b);
  });
  result.addEventListener("focusout", (e) => {
    if (e.target.closest(".play.error")) hideTip();
  });
  result.addEventListener("scroll", hideTip);
  window.addEventListener("scroll", hideTip, { passive: true });
}

async function submitTryIt(event) {
  event.preventDefault();
  const kind = document.getElementById("tryKind").value;
  const provider = document.getElementById("tryProvider").value;
  const forceRefresh = document.getElementById("tryForceRefresh").checked;
  const resultEl = document.getElementById("tryResult");
  const myToken = resetTryResult();
  const showPlain = (text) => {
    if (myToken !== ttsRenderToken) return; // a newer submission owns the result
    resultEl.classList.remove("lines");
    resultEl.textContent = text;
  };
  if (kind === "tts") {
    resultEl.classList.add("lines");
    resultEl.innerHTML = `<div class="ln status"><span class="spin-inline"></span>POST /tts …</div>`;
  }

  let resp;
  if (kind === "stt") {
    const audioBlob = recordedAudioBlob || document.getElementById("tryAudioFile").files[0];
    if (!audioBlob) {
      showPlain("Pick an audio file or record one first.");
      return;
    }
    const form = new FormData();
    form.append("audio", audioBlob, audioBlob.name || "recording.webm");
    form.append("provider", provider);
    const lang = document.getElementById("tryAudioLang").value.trim();
    if (lang) form.append("lang", lang);
    // No Content-Type header: the browser sets the multipart boundary.
    try {
      resp = await fetch(`${API_BASE}/stt`, { method: "POST", headers: authHeaders(), body: form });
    } catch (e) {
      showPlain(`Request failed: ${e.message}`);
      return;
    }
  } else {
    let body;
    try {
      body = JSON.parse(document.getElementById("tryBody").value || "{}");
    } catch (e) {
      showPlain(`Invalid JSON body: ${e.message}`);
      return;
    }
    // `/links` takes NO provider and 400s on one (TA13) — every other
    // kind requires exactly one.
    if (kind !== "links") body.provider = provider;
    if (forceRefresh) body.forceRefresh = true;
    try {
      resp = await fetch(`${API_BASE}/${kind}`, {
        method: "POST",
        headers: { ...authHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
    } catch (e) {
      showPlain(`Request failed: ${e.message}`);
      return;
    }
  }

  // Read the body once as text, then parse-and-restringify for two reasons
  // at once: pretty-printed indentation, and literal Unicode (IPA/Norwegian
  // characters) instead of however the wire bytes happened to be escaped.
  // A non-JSON body (e.g. an HTML error page) is shown verbatim.
  let raw;
  try {
    raw = await resp.text();
  } catch (e) {
    showPlain(`HTTP ${resp.status}\nReading the response failed: ${e.message}`);
    return;
  }
  let data = null;
  let display = raw;
  try {
    data = JSON.parse(raw);
    display = JSON.stringify(data, null, 2);
  } catch (e) {
    data = null;
  }
  if (myToken !== ttsRenderToken) return; // a newer submission owns the result
  if (kind === "tts" && data) renderTtsResult(resp.status, data, myToken);
  else showPlain(`HTTP ${resp.status}\n${display}`);
  refreshAll();
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("tryForm").addEventListener("submit", submitTryIt);
  document.getElementById("refreshBtn").addEventListener("click", refreshAll);
  document.getElementById("tryRecordBtn").addEventListener("click", toggleRecording);
  wireTryResult();
  refreshAll();
  loadSpeakers();
});

// ── Tabs (link-providers D9) ───────────────────────────────────────────────
//
// Overview holds what the page already showed (catalog, try-it, health);
// Settings holds configuration (filmot channels, speakers). The convention
// is the ecosystem's existing one: buttons carrying aria-selected, with
// Left/Right arrows moving between them.
function initTabs() {
  const tabs = Array.from(document.querySelectorAll(".tabs button"));
  if (!tabs.length) return;
  function select(button) {
    for (const tab of tabs) {
      const on = tab === button;
      tab.setAttribute("aria-selected", on ? "true" : "false");
      const pane = document.getElementById(tab.getAttribute("aria-controls"));
      if (pane) pane.hidden = !on;
    }
  }
  for (const tab of tabs) {
    tab.addEventListener("click", () => select(tab));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      event.preventDefault();
      const step = event.key === "ArrowRight" ? 1 : -1;
      const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
      next.focus();
      select(next);
    });
  }
  select(tabs[0]);  // Overview on load
}

// ── Filmot channels (link-providers L2/L3) ────────────────────────────────
//
// The operator's YouTube allowlist. Every edit writes through immediately
// and then re-reads BOTH the list and the URLs `/links` actually produces —
// the URL box is not computed here from the local array, it is the server's
// own answer, so "the page says it is on" can never diverge from what a
// caller gets.
let channelRows = [];

function channelNote(text, bad) {
  const note = document.getElementById("channelNote");
  if (!note) return;
  note.className = bad ? "addnote bad" : "addnote";
  note.textContent = text || "";
}

async function channelRequest(path, options) {
  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { ...authHeaders(), "Content-Type": "application/json", ...(options || {}).headers },
  });
  let body = null;
  try { body = await resp.json(); } catch (e) { body = null; }
  if (!resp.ok) {
    throw new Error((body && body.error) || `HTTP ${resp.status}`);
  }
  return body;
}

async function loadChannels() {
  const tbody = document.getElementById("channels");
  if (!tbody) return;
  try {
    const data = await channelRequest("/filmot-channels", { method: "GET" });
    channelRows = (data && data.channels) || [];
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="5" class="muted">Could not load channels: ${e.message}</td></tr>`;
    return;
  }
  renderChannels();
  refreshChannelUrls();
}

function renderChannels() {
  const tbody = document.getElementById("channels");
  tbody.textContent = "";
  if (!channelRows.length) {
    tbody.innerHTML =
      `<tr><td colspan="5" class="muted">No channels yet — paste a YouTube or filmot URL below. ` +
      `With an empty list, <code>filmot_channels</code> is not offered at all.</td></tr>`;
    paintChannelCount();
    return;
  }
  channelRows.forEach((row, index) => {
    const tr = document.createElement("tr");
    if (!row.enabled) tr.className = "off";

    const onCell = document.createElement("td");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = !!row.enabled;
    box.setAttribute("aria-label", `search ${row.name || row.id}`);
    box.addEventListener("change", () => saveChannel(row, { enabled: box.checked }, box));
    onCell.appendChild(box);

    const nameCell = document.createElement("td");
    nameCell.className = "lbl";
    const input = document.createElement("input");
    input.value = row.name || "";
    input.placeholder = "unnamed";
    input.setAttribute("aria-label", `name for ${row.id}`);
    // Written on blur, not per keystroke: a typed name is the operator's
    // own and must never be overwritten, so there is no reason to race it.
    input.addEventListener("change", () => saveChannel(row, { name: input.value }, input));
    nameCell.appendChild(input);

    const idCell = document.createElement("td");
    idCell.className = "chid";
    idCell.textContent = row.id;

    // Up/down rather than drag: the spec asks only that the order is stable
    // and stored, and buttons are reachable from the keyboard.
    const moveCell = document.createElement("td");
    for (const [label, delta, disabled] of [
      ["↑", -1, index === 0],
      ["↓", 1, index === channelRows.length - 1],
    ]) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "mv";
      button.textContent = label;
      button.disabled = disabled;
      button.setAttribute("aria-label", `move ${row.name || row.id} ${delta < 0 ? "up" : "down"}`);
      button.addEventListener("click", () => moveChannel(index, delta));
      moveCell.appendChild(button);
    }

    const removeCell = document.createElement("td");
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "rm";
    remove.textContent = "Remove";
    remove.addEventListener("click", () => removeChannel(row));
    removeCell.appendChild(remove);

    tr.append(onCell, nameCell, idCell, moveCell, removeCell);
    tbody.appendChild(tr);
  });
  paintChannelCount();
}

function paintChannelCount() {
  const element = document.getElementById("channelCount");
  if (!element) return;
  const on = channelRows.filter((row) => row.enabled).length;
  element.textContent = `${on} of ${channelRows.length} channels searched`;
}

async function saveChannel(row, patch, control) {
  try {
    const saved = await channelRequest(`/filmot-channels/${encodeURIComponent(row.id)}`, {
      method: "PUT",
      body: JSON.stringify(patch),
    });
    Object.assign(row, saved);
    channelNote("");
  } catch (e) {
    // The failure-reports-success shape this ecosystem keeps producing: a
    // checkbox that stays ticked while the server never stored it. Put the
    // control back where the server left it and say why.
    if (control) {
      if (control.type === "checkbox") control.checked = !!row.enabled;
      else control.value = row.name || "";
    }
    channelNote(`Not saved: ${e.message}`, true);
  }
  // A rename changes nothing the table's layout depends on, and rebuilding
  // it would replace the input the operator is still tabbing out of. Only
  // an enabled-toggle needs the redraw (it restyles the row and the count).
  if ("enabled" in patch) renderChannels();
  refreshChannelUrls();
}

async function moveChannel(index, delta) {
  const target = index + delta;
  if (target < 0 || target >= channelRows.length) return;
  const reordered = channelRows.slice();
  const [moved] = reordered.splice(index, 1);
  reordered.splice(target, 0, moved);
  try {
    const data = await channelRequest("/filmot-channels/order", {
      method: "POST",
      body: JSON.stringify({ ids: reordered.map((row) => row.id) }),
    });
    channelRows = (data && data.channels) || reordered;
    channelNote("");
  } catch (e) {
    channelNote(`Not reordered: ${e.message}`, true);
  }
  renderChannels();
  refreshChannelUrls();
}

async function removeChannel(row) {
  try {
    await channelRequest(`/filmot-channels/${encodeURIComponent(row.id)}`, { method: "DELETE" });
    channelNote(`Removed ${row.name || row.id}.`);
  } catch (e) {
    channelNote(`Not removed: ${e.message}`, true);
  }
  await loadChannels();
}

let addInFlight = false;

async function addChannel() {
  const input = document.getElementById("newChannel");
  const button = document.getElementById("addChannelBtn");
  // One add at a time. Enter and the button both call this, and two
  // overlapping adds of the same paste race each other into "already
  // listed" for rows the other request has not committed yet.
  if (addInFlight) return;
  const value = (input.value || "").trim();
  if (!value) {
    channelNote("Paste something first.", true);
    input.focus();
    return;
  }
  channelNote("Adding, and looking up the channel name…");
  addInFlight = true;
  if (button) button.disabled = true;
  let data;
  try {
    data = await channelRequest("/filmot-channels", {
      method: "POST",
      body: JSON.stringify({ input: value }),
    });
  } catch (e) {
    // The add commits per channel as it resolves each name, so a request
    // that failed or timed out may still have stored some of them. Re-read
    // rather than leaving the table showing the state before the attempt.
    channelNote(`${e.message} — re-reading the stored list.`, true);
    await loadChannels();
    input.select();
    return;
  } finally {
    addInFlight = false;
    if (button) button.disabled = false;
  }
  input.value = "";
  channelRows = (data && data.channels) || channelRows;
  renderChannels();
  refreshChannelUrls();

  const added = (data && data.added) || [];
  const skipped = (data && data.skipped) || [];
  const unresolved = (data && data.unresolved) || [];
  const parts = [];
  if (added.length) {
    const named = added.filter((row) => row.name).map((row) => row.name);
    parts.push(
      added.length === 1
        ? `Added ${named[0] || added[0].id}.`
        : `Added ${added.length} channels${named.length ? `: ${named.join(", ")}` : ""}.`,
    );
  }
  if (unresolved.length) {
    // D8: this is NOT a failed add. Say both halves in one breath.
    parts.push(
      `Channel name could not be read for ${unresolved.join(", ")} — type one in. ` +
      `The channel is added either way.`,
    );
  }
  if (skipped.length) parts.push(`Already listed: ${skipped.join(", ")}.`);
  channelNote(parts.join(" "));
}

// The URL box shows what `/links` ACTUALLY answers — the server's own
// output for a sample query, not a string this page builds. When no channel
// is enabled the provider is withheld from the answer entirely, and the box
// says so instead of showing a URL (D6).
async function refreshChannelUrls() {
  const scoped = document.getElementById("urlChannels");
  const plain = document.getElementById("urlPlain");
  if (!scoped || !plain) return;
  let links = [];
  try {
    const resp = await fetch(`${API_BASE}/links`, {
      method: "POST",
      headers: { ...authHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify({ query: "straks", lang: "nb", forceRefresh: true }),
    });
    const data = await resp.json();
    links = (data && data.links) || [];
  } catch (e) {
    scoped.textContent = `filmot_channels\ncould not be read: ${e.message}`;
    plain.textContent = "";
    return;
  }
  const byProvider = Object.fromEntries(links.map((link) => [link.provider, link.url]));
  scoped.textContent = byProvider.filmot_channels
    ? `filmot_channels\n${byProvider.filmot_channels}`
    : "filmot_channels\nnot offered — no channel is switched on";
  plain.textContent = `filmot\n${byProvider.filmot || "—"}`;
}

document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  const addButton = document.getElementById("addChannelBtn");
  if (addButton) addButton.addEventListener("click", addChannel);
  const newChannel = document.getElementById("newChannel");
  if (newChannel) {
    newChannel.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      addChannel();
    });
  }
  loadChannels();
});
