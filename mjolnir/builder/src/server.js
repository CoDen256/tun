import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { runForecast, runPublish } from "./pipeline.js";
import { checkOccurrenceIntegrity } from "./integrity.js";
import { recentBuildJobs, getBuildJob } from "./buildJobs.js";
import { buildGrammarRuleLookup } from "./stabburClient.js";
import { getSchedule, setSchedule } from "./schedulerConfig.js";
import { recentNoOpTicks } from "./noOpTicks.js";
import { getLoudnessRule, setLoudnessRule } from "./loudnessRule.js";
import { measureExistingCards } from "./audioRetrospective.js";
import { readLiftLog } from "./audioLog.js";
import { stripHtml } from "./batchHistory.js";
import { jobLogLines, makeDbLogger } from "./jobLogs.js";
import { getActiveMeta } from "./logicBundle.js";
import { renderShell, escapeHtml } from "./layout.js";
import { iconLink } from "../../../libs/jsservice/icons.js";
import { requireAuth } from "../../../libs/jsservice/auth.js";
import { shipOrderForDeck } from "./cardFlow.js";
import { getAll as getAllCardContent } from "./cardContent.js";
import { getCardAudioState } from "./mint.js";
import { describeLastRun } from "./runStatus.js";
import { buildStripModel, renderShipStripsBody } from "./shipStrips.js";
// builder-ship-strips 3.11: the drawer renders a real card through the
// SHARED card-preview capability, from the style map the extractor pulls
// out of the stock bundle — never a second, hand-typed approximation.
// Builder is its own process but the same monorepo and the same Postgres
// (D-P3); cross-importing hub's module is the established pattern here
// (pipeline.js already imports ../../src/injectDeck.js).
import {
  cardPreviewStyleBlock,
  cardPreviewClientScript,
  cardPreviewInlineHtml,
} from "../../hub/src/cardPreview.js";
import { getCardPreviewData } from "../../hub/src/cardPreviewStyle.js";

function sendJson(res, status, body) {
  const data = JSON.stringify(body);
  res.writeHead(status, { "Content-Type": "application/json; charset=utf-8", "Content-Length": Buffer.byteLength(data) });
  res.end(data);
}

async function readJson(req) {
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  const body = Buffer.concat(chunks);
  return body.length ? JSON.parse(body.toString("utf8")) : {};
}

// ---- Forecast & publish (occurrence-level, D-H2) ----

// D109: factored out from `renderForecastPage` so hub can reuse this exact
// markup directly (importing it, not duplicating it) when rendering
// builder's pages inside hub's own shell — see hub/src/layout.js's "Builder"
// nav group comment. Replaces the earlier iframe-based "unified console"
// (D-C9), reverted: it doubled chrome and the workbench's own light theme
// read worse than the operator wanted.
// A DEGRADED PANEL HAS TO BE VISIBLE, OR IT IS NOT A SIGNAL (2026-11-14, P57).
//
// The forecast already degraded to an EMPTY shape with `degraded: true` and a
// `reason` when stabbur was unreachable — and then rendered that empty shape
// as a perfectly ordinary page: "nothing would ship right now", which is also
// exactly what a healthy, idle pipeline looks like. The two states were
// indistinguishable to the operator, so the dependency fault read as good
// news. Same family as P45/P47: quietly wrong beats loudly broken only until
// someone acts on it.
//
// Rendered here rather than in either server, so hub's copy of this page
// (which reuses this exact function) cannot drift from builder's.
function renderForecastDegradedBanner(forecast) {
  if (!forecast || !forecast.degraded) return "";
  const why = String(forecast.reason || "stabbur unavailable");
  return `<div class="panel" style="border-color:#8a4b2a">
  <div class="panel-head"><h3>Forecast unavailable — stabbur is not answering</h3></div>
  <div class="inline-note" style="margin:0 18px 14px;">
    Every panel below that comes from the pull is <strong>empty because the pull
    failed</strong>, not because nothing is eligible. Recent jobs, recent
    batches and the active logic bundle come from this service's own database
    and are accurate. Devices are unaffected — updates are served off disk.
    <div class="mono" style="opacity:.7;margin-top:8px">${escapeHtml(why)}</div>
  </div>
</div>`;
}

// flush-record-atomicity (D-FA4): the occurrence-ledger integrity banner.
//
// Renders ONLY when `checkOccurrenceIntegrity` (builder/src/integrity.js)
// finds something — zero anomalies is zero UI, deliberately: a permanent
// green "all good" panel is read once and never again, and this has to be
// noticeable on the one morning it is not green. On 2026-11-10 the opposite
// was true: 13 lost `E` occurrences were found by accident, days later,
// because nothing on any page could have shown them.
//
// Exported on its own (not only via `buildForecastBody`) because the
// `builder-ship-strips` change renders the same banner on its new page. One
// check, one renderer, two call sites — never a second implementation.
export function renderIntegrityBanner(integrity) {
  if (!integrity || integrity.anomalies.length === 0) return "";
  const byKind = new Map();
  for (const a of integrity.anomalies) {
    if (!byKind.has(a.kind)) byKind.set(a.kind, []);
    byKind.get(a.kind).push(a);
  }
  const LABEL = {
    missing: "owed occurrences that exist nowhere — shipped, staged or queued",
    duplicate: "occurrences that exist in more than one place",
    orderBreak: "cards whose E shipped while their own A never did (D91)",
  };
  const sections = [...byKind.entries()]
    .map(([kind, items]) => {
      const ids = items.map((a) => `<span class="mono">${escapeHtml(a.cardId)}</span>`).join(", ");
      return `<div style="margin-top:8px"><strong>${items.length}</strong> ${escapeHtml(LABEL[kind] || kind)}:
        <div style="margin-top:4px">${ids}</div>
        <div class="mono" style="opacity:.7;margin-top:4px">${escapeHtml(items[0].detail)}</div>
      </div>`;
    })
    .join("");
  return `<div class="panel panel-pad" style="border-color: var(--err); margin-bottom:16px;">
    <strong style="color: var(--err);">⚠ Occurrence-ledger integrity: ${integrity.anomalies.length} anomal${integrity.anomalies.length === 1 ? "y" : "ies"}.</strong>
    Every minted card must have each occurrence it owes in exactly one of
    shipped / staged / pending, exactly once, with its A shipped before its E.
    ${sections}
    ${integrity.truncated ? `<div style="margin-top:8px;opacity:.7">(list truncated — more anomalies exist than are shown)</div>` : ""}
  </div>`;
}

// card-flow-view: deck title/description for the summary row's subtitle —
// one query for every deck the forecast actually reports on, not one per
// deck (same batching discipline as `batchDetails` below). Exported so hub
// can reuse it directly (D109's "importing it, not duplicating it"), same
// as `buildForecastBody` itself — `/mjolnir/builder/forecast` needs this
// data too, not just builder's own `/builder` route.
export async function loadDeckMeta(pool, deckCodes) {
  if (deckCodes.length === 0) return new Map();
  const { rows } = await pool.query("SELECT code, title, description FROM decks WHERE code = ANY($1)", [deckCodes]);
  return new Map(rows.map((r) => [r.code, { title: r.title, description: r.description || "" }]));
}

// card-flow-view (design.md's Risk 1 mitigation): only decks with actual
// `card_slots` rows get a full ship-order reconstruction — a deck surfaced
// purely because it has newly-eligible notes this run but hasn't minted
// anything yet has nothing to reconstruct (shipOrderForDeck would just
// return empty arrays, so skipping it here is a pure optimization, not a
// correctness difference). Exported for the same reason as `loadDeckMeta`.
export async function loadShipOrders(pool, forecast) {
  const shipOrders = new Map();
  for (const d of forecast.byDeck) {
    if (d.mintedCount === 0) {
      shipOrders.set(d.deckCode, { shipped: [], staged: [], open: 0 });
      continue;
    }
    shipOrders.set(d.deckCode, await shipOrderForDeck(pool, d.deckCode));
  }
  return shipOrders;
}

// builder-ship-strips (D-SS1): THE primary page. One body function, two
// shells (D109) — builder serves it at `/builder`, hub re-renders the
// identical markup at `/mjolnir/builder/forecast` inside its own chrome.
//
// Carried over from the forecast page it replaces: the active-logic-bundle
// banner (now the header's chip), the degraded-dependency banner (P57), the
// occurrence-ledger integrity banner, the global totals and Publish now.
// REMOVED from this page: the 5-stage pipeline rail (it restated
// numerically what the strip shows spatially) and the past-batches section
// (covered by the run log and hub's publish history).
export function buildShipStripsBody({
  forecast,
  deckMeta = new Map(),
  shipOrders = new Map(),
  activeLogicBundle = null,
  integrity = null,
  runState = { kind: "none" },
  logsBase = "/builder/logs",
  // AP5: every card's currently-published audio state (`mint.js`'s
  // `getCardAudioState`) and the most recent SUCCESSFUL build id — together
  // these decide whether an occurrence's audio marker reflects THIS
  // publish specifically, not merely "ever lifted" (design.md AP5).
  audioByCard = new Map(),
  latestBuildId = null,
}) {
  return renderShipStripsBody({
    model: buildStripModel({ forecast, shipOrders, deckMeta, audioByCard, latestBuildId }),
    activeLogicBundle,
    banners: renderIntegrityBanner(integrity) + renderForecastDegradedBanner(forecast),
    runState,
    logsBase,
  });
}

// AP5/task 7.1: every card id that could appear as a cell in the strip —
// shipped, staged (existing or newly-staged this run), or pending — so
// `getCardAudioState` is queried once, for exactly the cards this render
// needs, same batching discipline as `loadDeckMeta`/`loadShipOrders`.
export function cardIdsInView(forecast, shipOrders) {
  const ids = new Set();
  for (const order of shipOrders.values()) {
    for (const o of order.shipped || []) ids.add(o.cardId);
    for (const o of order.staged || []) ids.add(o.cardId);
  }
  for (const o of forecast.wouldShip || []) ids.add(o.cardId);
  for (const o of forecast.wouldQueue || []) ids.add(o.cardId);
  for (const u of forecast.wouldUpdate || []) ids.add(u.cardId);
  return [...ids];
}

// The card-preview stylesheet and client script are page-level (one copy
// per page, not per card) — the drawer fetches only a card's own markup.
const CARD_PREVIEW_PAGE_ASSETS = `<style>${cardPreviewStyleBlock()}</style>\n<script>${cardPreviewClientScript()}</script>`;

export function shipStripsPageExtras() {
  return CARD_PREVIEW_PAGE_ASSETS;
}

function renderShipStripsPage(args) {
  return renderShell({
    title: "mjolnir / builder — ship strips",
    activeHref: "/builder",
    body: buildShipStripsBody(args) + CARD_PREVIEW_PAGE_ASSETS,
  });
}

// The empty forecast shape, shared by both servers' degraded paths — it has
// to match `runForecast`'s real one exactly or the renderers throw and the
// page is lost by a different route than the one being guarded against.
export function emptyForecast(reason) {
  return {
    wouldShip: [],
    wouldQueue: [],
    byDeck: [],
    wouldUpdate: [],
    totalPulled: 0,
    totalAlreadyMinted: 0,
    degraded: true,
    reason: reason || "stabbur unavailable",
  };
}

// ---- Schedule ----

export function buildScheduleBody(schedule) {
  const row = (kind, checked, inner) =>
    `<label class="radio-row ${checked ? "active" : ""}"><input type="radio" name="sched" value="${kind}" ${checked ? "checked" : ""}> ${inner}</label>`;

  return `
<div class="page-head"><div><h2>Schedule</h2><div class="page-sub">Automatic publishing, independent of the button on the forecast page.</div></div></div>
<div class="panel panel-pad">
  <div class="schedule-options">
    ${row("daily", schedule.kind === "daily", `Every night at <input type="text" id="daily-at" value="${escapeHtml(schedule.kind === "daily" ? schedule.at : "02:00")}">`)}
    ${row("interval", schedule.kind === "interval", `Every <input type="text" id="interval-hours" value="${schedule.kind === "interval" ? schedule.hours : 6}"> hours`)}
    ${row("manual", schedule.kind === "manual", "Manual only — never run automatically")}
  </div>
  <div style="margin-top:16px;"><button class="btn-primary" id="save-btn">Save schedule</button></div>
  <div id="result" class="inline-note"></div>
</div>
<script>
document.querySelectorAll('input[name="sched"]').forEach((r) => r.addEventListener('change', () => {
  document.querySelectorAll('.radio-row').forEach((row) => row.classList.remove('active'));
  r.closest('.radio-row').classList.add('active');
}));
document.getElementById('save-btn').addEventListener('click', async () => {
  const kind = document.querySelector('input[name="sched"]:checked').value;
  let schedule;
  if (kind === 'daily') schedule = { kind: 'daily', at: document.getElementById('daily-at').value };
  else if (kind === 'interval') schedule = { kind: 'interval', hours: Number(document.getElementById('interval-hours').value) };
  else schedule = { kind: 'manual' };
  const res = await fetch('/builder/api/schedule', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(schedule) });
  document.getElementById('result').textContent = res.ok ? 'saved — takes effect on the next scheduling check, no restart needed' : 'error saving schedule';
});
</script>`;
}

function renderSchedulePage(schedule) {
  return renderShell({
    title: "mjolnir / builder — schedule",
    activeHref: "/builder/schedule",
    body: buildScheduleBody(schedule),
  });
}

// ---- Audio (AP4) ----

// Visual reference `mockups/mjolnir-audio.html` (design.md AP4, accepted by
// the operator 2026-12-15): the rule form, then the retrospective pass on
// the same page. Exact spacing/wording are the builder's own (tasks.md 6.7);
// the information and grouping follow the mockup.
export function buildAudioBody(rule) {
  return `
<div class="page-head"><div><h2>Audio</h2><div class="page-sub">Card audio is measured and lifted when it publishes, after it is trimmed to the note's selection. stabbur's own recordings are never modified — the lifted copy lives in the bundle alongside the trimmed and transcoded ones.</div></div></div>

<div class="panel panel-pad">
  <h3 style="margin-top:0">Loudness rule — applies to every publish from now on</h3>
  <div class="schedule-options" style="display:grid;grid-template-columns:max-content auto;gap:10px 14px;align-items:center;max-width:520px">
    <label for="floor">Lift anything quieter than</label>
    <div><input type="number" id="floor" step="0.5" value="${escapeHtml(rule.liftFloor)}"> LUFS</div>
    <label for="target">Lift it to</label>
    <div><input type="number" id="target" step="0.5" value="${escapeHtml(rule.target)}"> LUFS</div>
    <label for="maxgain">Never add more than</label>
    <div><input type="number" id="maxgain" step="1" value="${escapeHtml(rule.maxGain)}"> dB</div>
    <label for="silencefloor">Leave alone below</label>
    <div><input type="number" id="silencefloor" step="1" value="${escapeHtml(rule.silenceFloor)}"> LUFS</div>
  </div>
  <p class="inline-note" style="margin:10px 0 0">Clips at or above the floor ship untouched. Below the silence floor, there is no speech left to amplify — those clips are reported, never silently skipped.</p>
  <div style="margin-top:14px"><button class="btn-primary" id="rule-save-btn">Save rule</button> <span id="rule-save-ok" style="display:none;color:var(--ok);font-weight:600;font-size:12.5px;margin-left:8px">Saved</span></div>
</div>

<div class="panel panel-pad" style="margin-top:18px">
  <h3 style="margin-top:0">Cards already published — nothing changes until you apply</h3>
  <div id="pre-measure">
    <p class="inline-note" style="margin:0 0 12px">Measure the audio already on the phone against the rule above, hear the difference, and decide.</p>
    <button class="btn-primary" id="measure-btn">Measure existing cards</button>
    <p class="inline-note" id="measure-first-note" style="margin:10px 0 0">The first pass over a card is slow — its clip is fetched and run through ffmpeg. Every measurement is remembered, so later passes are near-instant.</p>
  </div>
  <div id="measure-progress" style="display:none;max-width:560px;margin-top:6px" role="status" aria-live="polite">
    <div style="display:flex;align-items:baseline;gap:10px;margin-bottom:8px;font-weight:650">
      <span id="measure-progress-text">Measuring…</span>
      <span id="measure-progress-pct" class="mono" style="margin-left:auto;font-size:12px;opacity:.7"></span>
    </div>
    <div id="measure-bar" role="progressbar" aria-valuemin="0" aria-valuemax="1" aria-valuenow="0" aria-label="Measuring cards" style="height:10px;border-radius:6px;border:1px solid var(--border);overflow:hidden">
      <div id="measure-bar-fill" style="height:100%;width:0%;background:var(--accent)"></div>
    </div>
    <div class="inline-note" id="measure-progress-now" style="margin-top:8px"></div>
  </div>
  <div id="measure-out" style="display:none">
    <p id="measure-summary" class="inline-note"></p>
    <p id="measure-cache" class="inline-note mono" style="margin:0 0 12px"></p>
    <div id="changed-wrap"></div>
    <p class="inline-note" style="margin:10px 0 0"><b>▶ original</b> is always stabbur's untouched recording, not what is on the phone — so a card the rule already lifted can still be heard against its source. <b>▶ after</b> is the clip this pass would ship.</p>
    <h4 style="margin:18px 0 8px">Not changing</h4>
    <div id="unchanged-wrap"></div>
    <div id="apply-row" style="margin-top:16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap">
      <button class="btn-primary" id="apply-btn">Apply</button>
      <span class="inline-note" id="apply-note" style="margin:0"></span>
    </div>
    <div id="applied-note" style="display:none;margin-top:12px" class="inline-note"></div>
  </div>
</div>
<div class="panel panel-pad" id="lift-log-panel" style="margin-top:18px">
  <h3 style="margin-top:0">Audio change log <span class="inline-note" style="font-weight:400">append-only · one entry per card per lift</span></h3>
  <div id="lift-log-body"><p class="inline-note">Loading…</p></div>
</div>
<audio id="audio-player" style="display:none"></audio>
<script>
(function () {
  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  document.getElementById('rule-save-btn').addEventListener('click', async function () {
    const rule = {
      liftFloor: Number(document.getElementById('floor').value),
      target: Number(document.getElementById('target').value),
      maxGain: Number(document.getElementById('maxgain').value),
      silenceFloor: Number(document.getElementById('silencefloor').value),
    };
    const res = await fetch('/builder/api/audio/rule', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(rule) });
    if (res.ok) {
      const ok = document.getElementById('rule-save-ok');
      ok.style.display = 'inline';
      setTimeout(function () { ok.style.display = 'none'; }, 1800);
    }
  });

  var player = document.getElementById('audio-player');
  function play(sha) {
    if (!sha) return;
    player.src = '/builder/api/audio/blob?sha=' + encodeURIComponent(sha);
    player.play().catch(function () {});
  }
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('button[data-play]');
    if (!btn) return;
    play(btn.getAttribute('data-play'));
  });

  var lastChanged = [];
  function fmtLufs(v) { return v == null ? '—' : v.toFixed(1); }
  function changedTable(rows) {
    if (rows.length === 0) return '<p class="inline-note">no cards would change</p>';
    var trs = rows.map(function (r) {
      return '<tr><td class="mono">' + escapeHtml(r.cardId) + '</td><td>' + escapeHtml(r.noteText) + '</td>' +
        '<td class="mono">' + fmtLufs(r.loudnessBefore) + '</td>' +
        '<td class="mono">+' + fmtLufs(r.gainDb) + '</td>' +
        '<td class="mono">' + fmtLufs(r.loudnessAfter) + '</td>' +
        '<td><button type="button" data-play="' + escapeHtml(r.sourceSha256 || '') + '">▶ original</button> ' +
        '<button type="button" data-play="' + escapeHtml(r.afterSha256 || '') + '">▶ after</button></td></tr>';
    }).join('');
    return '<table class="mono" style="width:100%;font-size:12.5px"><thead><tr><th>Card</th><th>Note</th><th>Now</th><th>Gain</th><th>After</th><th>Hear it</th></tr></thead><tbody>' + trs + '</tbody></table>';
  }
  function unchangedTable(rows) {
    if (rows.length === 0) return '<p class="inline-note">nothing else to report</p>';
    var trs = rows.map(function (r) {
      return '<tr><td class="mono">' + escapeHtml(r.cardId) + '</td><td>' + escapeHtml(r.noteText) + '</td>' +
        '<td class="mono">' + fmtLufs(r.loudnessBefore) + '</td><td>' + escapeHtml(r.reason || '') + '</td><td>' +
        (r.sourceSha256 ? '<button type="button" data-play="' + escapeHtml(r.sourceSha256) + '">▶ original</button> ' : '') +
        (r.afterSha256 && r.afterSha256 !== r.sourceSha256 ? '<button type="button" data-play="' + escapeHtml(r.afterSha256) + '">▶ after</button>' : '') +
        '</td></tr>';
    }).join('');
    return '<table class="mono" style="width:100%;font-size:12.5px"><thead><tr><th>Card</th><th>Note</th><th>Now</th><th>Why</th><th>Hear it</th></tr></thead><tbody>' + trs + '</tbody></table>';
  }

  function showResult(body, ms) {
    lastChanged = body.changed;
    document.getElementById('measure-out').style.display = 'block';
    document.getElementById('measure-summary').textContent =
      body.changed.length + ' of ' + body.totalWithAudio + ' cards would be lifted · ' + body.unchanged.length + ' not changing';
    var c = body.cache || { hits: 0, fresh: 0 };
    document.getElementById('measure-cache').textContent =
      body.totalWithAudio + ' cards · ' + c.hits + ' from stored measurements, ' + c.fresh + ' measured afresh' +
      (ms != null ? ' · ' + (ms / 1000).toFixed(1) + 's' : '');
    document.getElementById('changed-wrap').innerHTML = changedTable(body.changed);
    document.getElementById('unchanged-wrap').innerHTML = unchangedTable(body.unchanged);
    document.getElementById('apply-btn').textContent = 'Apply to these ' + body.changed.length;
    document.getElementById('apply-btn').disabled = body.changed.length === 0;
    document.getElementById('apply-note').textContent = body.changed.length
      ? 'Each lifted card gets a new audio file — the device re-downloads exactly those ' + body.changed.length + ' clips on its next pull.'
      : '';
    document.getElementById('applied-note').style.display = 'none';
  }
  function setProgress(p) {
    var text = document.getElementById('measure-progress-text');
    var fill = document.getElementById('measure-bar-fill');
    var bar = document.getElementById('measure-bar');
    var pct = document.getElementById('measure-progress-pct');
    var now = document.getElementById('measure-progress-now');
    if (p.phase === 'fetch') {
      text.textContent = 'Fetching clips from stabbur… ' + p.done + ' of ' + p.total;
      now.textContent = 'Downloading audio blobs that are not on disk yet.';
    } else {
      text.textContent = 'Measuring ' + p.done + ' of ' + p.total + ' cards…';
      now.textContent = p.cardId ? p.cardId : '';
    }
    var frac = p.total ? p.done / p.total : 0;
    fill.style.width = (frac * 100).toFixed(1) + '%';
    bar.setAttribute('aria-valuemax', String(p.total || 1));
    bar.setAttribute('aria-valuenow', String(p.done));
    pct.textContent = Math.round(frac * 100) + '%';
  }
  // The measure endpoint streams server-sent events: one "progress" record per
  // card and a final "result" (or "error") record.
  async function measure() {
    var btn = document.getElementById('measure-btn');
    btn.disabled = true;
    btn.textContent = 'Measuring…';
    lastChanged = [];
    var prog = document.getElementById('measure-progress');
    prog.style.display = 'block';
    document.getElementById('measure-out').style.display = 'none';
    document.getElementById('measure-first-note').style.display = 'none';
    setProgress({ phase: 'fetch', done: 0, total: 0 });
    var started = Date.now();
    var finished = false;
    try {
      const res = await fetch('/builder/api/audio/measure');
      if (!res.ok || !res.body) throw new Error('measure failed (' + res.status + ')');
      var reader = res.body.getReader();
      var decoder = new TextDecoder();
      var buf = '';
      function handle(rec) {
        if (rec.type === 'progress') setProgress(rec);
        else if (rec.type === 'result') { finished = true; showResult(rec.result, Date.now() - started); }
        else if (rec.type === 'error') throw new Error(rec.error || 'measure failed');
      }
      for (;;) {
        var chunk = await reader.read();
        if (chunk.done) break;
        buf += decoder.decode(chunk.value, { stream: true });
        var parts = buf.split('\\n\\n');
        buf = parts.pop();
        parts.forEach(function (part) {
          var line = part.split('\\n').filter(function (l) { return l.indexOf('data:') === 0; }).map(function (l) { return l.slice(5).trim(); }).join('');
          if (line) handle(JSON.parse(line));
        });
      }
      if (!finished) throw new Error('the measure pass ended before it reported a result');
    } catch (err) {
      document.getElementById('measure-progress-text').textContent = 'Measure failed: ' + err.message;
      document.getElementById('measure-progress-now').textContent = 'Nothing was changed. You can run it again.';
    } finally {
      btn.disabled = false;
      btn.textContent = finished ? 'Measure again' : 'Measure existing cards';
      if (finished) prog.style.display = 'none';
    }
  }
  document.getElementById('measure-btn').addEventListener('click', measure);

  function fmtWhen(iso) { var d = new Date(iso); return isNaN(d) ? '' : d.toLocaleString([], { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }); }
  function fmtTime(iso) { var d = new Date(iso); return isNaN(d) ? '' : d.toLocaleTimeString([], { hour12: false }); }
  async function loadLog() {
    var el = document.getElementById('lift-log-body');
    try {
      const res = await fetch('/builder/api/audio/log');
      const builds = await res.json();
      if (!res.ok) throw new Error(builds.error || 'could not load the log');
      if (builds.length === 0) {
        el.innerHTML = '<div class="inline-note" style="border:1px dashed var(--border);border-radius:7px;padding:16px 18px;max-width:70ch">' +
          '<b>Nothing has been lifted since this log began.</b><br>' +
          'Lifts that publishes made before the log existed are not recorded. To hear any card against its original, ' +
          'use <b>Measure existing cards</b> above — its <b>▶ original</b> always plays stabbur’s untouched recording.</div>';
        return;
      }
      var rows = builds.map(function (b) {
        var head = '<tr class="build-head"><td colspan="8"><b class="mono">' + escapeHtml(b.buildId) + '</b> · ' + escapeHtml(fmtWhen(b.liftedAt)) +
          ' · ' + b.cardCount + ' card' + (b.cardCount === 1 ? '' : 's') + ' lifted</td></tr>';
        var entries = b.entries.map(function (e) {
          return '<tr><td class="mono">' + escapeHtml(fmtTime(e.liftedAt)) + '</td><td class="mono">' + escapeHtml(b.buildId) + '</td>' +
            '<td class="mono">' + escapeHtml(e.cardId) + '</td><td>' + escapeHtml(e.noteText) + '</td>' +
            '<td class="mono">' + fmtLufs(e.loudnessBefore) + '</td><td class="mono">+' + fmtLufs(e.gainDb) + '</td><td class="mono">' + fmtLufs(e.loudnessAfter) + '</td>' +
            '<td><button type="button" data-play="' + escapeHtml(e.sourceSha256) + '">▶ original</button> ' +
            '<button type="button" data-play="' + escapeHtml(e.publishedSha256) + '">▶ published</button></td></tr>';
        }).join('');
        return head + entries;
      }).join('');
      el.innerHTML = '<table class="mono" style="width:100%;font-size:12.5px"><thead><tr><th>When</th><th>Build</th><th>Card</th><th>Note</th><th>Before</th><th>Gain</th><th>After</th><th>Hear it</th></tr></thead><tbody>' + rows + '</tbody></table>';
    } catch (err) {
      el.innerHTML = '<p class="inline-note">Could not load the change log: ' + escapeHtml(err.message) + '</p>';
    }
  }
  loadLog();

  document.getElementById('apply-btn').addEventListener('click', async function () {
    if (lastChanged.length === 0) return;
    if (!confirm('Apply the lift to ' + lastChanged.length + ' card(s)? The device will re-download exactly those clips on its next pull.')) return;
    this.disabled = true;
    const res = await fetch('/builder/api/audio/apply', { method: 'POST' });
    const body = await res.json();
    const note = document.getElementById('applied-note');
    note.style.display = 'block';
    note.textContent = res.ok
      ? 'Applied — ' + (body.liftedCount != null ? body.liftedCount : lastChanged.length) + ' card(s) lifted, published as ' + (body.buildId || 'the next build') + '.'
      : 'Apply failed: ' + (body.error || 'unknown error');
    if (res.ok) { measure(); loadLog(); }
  });
})();
</script>`;
}

function renderAudioPage(rule) {
  return renderShell({
    title: "mjolnir / builder — audio",
    activeHref: "/builder/audio",
    body: buildAudioBody(rule),
  });
}

// ---- Run log ----

// AP2/task 5.2: a no-op tick, rendered distinctly from a build job — no
// link (there is nothing to open: no phases, no content, no outcome), a
// neutral pill, and its own reason line rather than `job #N`.
function noOpTickRow(tick) {
  return `<div class="tl-row">
        <div class="tl-time">${escapeHtml(new Date(tick.at).toISOString())}</div>
        <div class="tl-rail"><div class="tl-dot"></div></div>
        <div class="tl-body">
          <div class="tl-title">Scheduled tick <span class="pill pill-neutral">nothing published</span></div>
          <div class="tl-detail">${escapeHtml(tick.reason)}</div>
        </div>
      </div>`;
}

// `basePath` lets a caller mounting this elsewhere (hub's own
// `/mjolnir/builder/logs`) keep the job-detail links pointed at itself
// instead of hardcoding builder's own standalone `/builder/logs` path.
//
// AP2: `noOpTicks` (design.md's "a scheduled run that publishes nothing is
// still recorded") are merged into the SAME timeline as `jobs`, ordered by
// time together — a quiet scheduler and a stopped one must read differently
// on first glance, which a separate list below the fold would not achieve.
// Each renders via `noOpTickRow`, never as a `<a href="...?job=">` link:
// AP-07 requires a no-op tick cannot be opened as a build.
export function buildLogsBody(jobs, selectedJob, logLines, basePath = "/builder/logs", noOpTicks = []) {
  const jobRows = jobs.map((j) => {
    const dotClass = j.status === "succeeded" ? "ok" : j.status === "failed" ? "err" : "";
    const pillClass = j.status === "succeeded" ? "pill-ok" : j.status === "failed" ? "pill-err" : "pill-neutral";
    const title = j.status === "succeeded" ? `Published ${escapeHtml(j.build_id || "?")}` : j.status === "failed" ? "Failed" : "Running";
    return {
      at: new Date(j.requested_at).getTime(),
      html: `<div class="tl-row">
        <div class="tl-time">${escapeHtml(new Date(j.requested_at).toISOString())}</div>
        <div class="tl-rail"><div class="tl-dot ${dotClass}"></div></div>
        <div class="tl-body">
          <div class="tl-title"><a href="${basePath}?job=${j.id}">${title}</a> <span class="pill ${pillClass}">${escapeHtml(j.status)}</span></div>
          <div class="tl-detail">${j.error ? escapeHtml(j.error) : `job #${j.id}`}</div>
        </div>
      </div>`,
    };
  });
  const tickRows = noOpTicks.map((t) => ({ at: new Date(t.at).getTime(), html: noOpTickRow(t) }));
  const rows = [...jobRows, ...tickRows]
    .sort((a, b) => b.at - a.at)
    .map((r) => r.html)
    .join("\n");

  const logOutput = selectedJob
    ? `<div class="panel-head" style="border-top:1px solid var(--border-soft);"><h3>job #${selectedJob.id}${selectedJob.build_id ? ` — ${escapeHtml(selectedJob.build_id)}` : ""} — full output</h3></div>
    <div class="panel-pad">
      ${logLines.map((l) => `<div class="log-line">${escapeHtml(new Date(l.at).toISOString())} ${escapeHtml(l.line)}</div>`).join("\n") || "no log lines recorded for this job"}
    </div>`
    : "";

  return `
<div class="page-head"><div><h2>Run log</h2></div></div>
<div class="panel">
  <div class="panel-head"><h3>Recent runs</h3></div>
  <div class="panel-pad"><div class="timeline">${rows || "no runs yet"}</div></div>
  ${logOutput}
</div>`;
}

function renderLogsPage(jobs, selectedJob, logLines, noOpTicks) {
  return renderShell({
    title: "mjolnir / builder — run log",
    activeHref: "/builder/logs",
    body: buildLogsBody(jobs, selectedJob, logLines, "/builder/logs", noOpTicks),
  });
}

export function createServer(pool, config, boot) {
  let measureInFlight = false;
  return http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, "http://localhost");

      // unified-auth 4.1/4.2. /builder/login and its cookie are GONE — the
      // gateway is the gate (`basic_auth`, then `X-Tun-Operator`). This check
      // rejects anything that reached the container without going through it,
      // and is UNCONDITIONAL: the old gate disabled itself when
      // OPERATOR_AUTH_TOKEN was unset, so a missing value meant an open
      // console. The marker needs no configured value, so nothing can be
      // forgotten into openness.
      // `prefix` is what exempts this service's container probe, and the
      // exemption itself lives in libs/jsservice/auth.js (2026-11-14, P54).
      // The health branch used to sit ABOVE this call, outside the try, in
      // its own bare block — one of three hand-written exemptions at three
      // different paths across the three Node services.
      if (!requireAuth(req, res, config.internalToken, { prefix: "/builder" })) return;

      // Liveness AND readiness for the container probe — the one
      // unauthenticated path, exempted by the shared check above. 503 when
      // degraded, because a 200 whose body says "degraded" is not a signal
      // anything reads (P45).
      if (url.pathname === "/builder/_health") {
        const ready = boot ? boot.dbReady() : true;
        const payload = JSON.stringify({ service: "mjolnir-builder", status: boot ? boot.status() : "ready", db: ready });
        res.writeHead(ready ? 200 : 503, { "Content-Type": "application/json; charset=utf-8", "Content-Length": Buffer.byteLength(payload) });
        return res.end(payload);
      }

      if (req.method === "GET" && url.pathname === "/builder/api/forecast") {
        return sendJson(res, 200, await runForecast(pool, config));
      }
      // /builder/ui is an alias for the bare path, kept for existing links
      // and bookmarks. It is no longer "the convention": unified-auth 5.1
      // moved stabbur's and smia's UIs to their prefix roots and 5.5
      // superseded D46's /ui mount point, so `/builder` is the entry point
      // and `/builder/ui` is simply the same page.
      // READINESS GATE. The forecast panel already degrades when stabbur is
      // unreachable, but the other three queries on this page read builder's
      // OWN database — so with postgres down the page still 500'd, just by a
      // different route. Degrade to an honest 503 rather than a driver error.
      if (boot && !boot.dbReady() && url.pathname.startsWith("/builder")
          && url.pathname !== "/builder/_health" && url.pathname !== "/builder/login") {
        // Not `boot.lastError().message` - that is the raw driver text and
        // names internal hostnames ("getaddrinfo ENOTFOUND postgres"). It
        // stays in the log, which already records it on every attempt.
        const why = "the database is not reachable";
        if (url.pathname.includes("/api/")) {
          const payload = JSON.stringify({ error: "database unavailable", detail: why });
          res.writeHead(503, { "Content-Type": "application/json; charset=utf-8", "Content-Length": Buffer.byteLength(payload) });
          return res.end(payload);
        }
        const html = `<!doctype html><meta charset="utf-8"><title>builder — database unavailable</title>${iconLink("mjolnir-builder")}
          <body style="font-family:system-ui;background:#14171c;color:#e8e6e1;padding:3rem">
          <h2>Database unavailable</h2>
          <p>The builder console needs the database, which is not reachable right
          now. Scheduled builds retry on their own and devices are unaffected —
          updates are served off disk.</p>
          <p style="opacity:.6"><code>${String(why).replace(/[<&]/g, "")}</code></p>
          <p><a style="color:#c6703f" href="/mjolnir">← workbench</a></p></body>`;
        res.writeHead(503, { "Content-Type": "text/html; charset=utf-8" });
        return res.end(html);
      }

      if (
        req.method === "GET" &&
        (url.pathname === "/builder" || url.pathname === "/builder/" || url.pathname === "/builder/ui")
      ) {
        // DEGRADE TO A LOST FEATURE, NOT A LOST PAGE.
        //
        // `runForecast` pulls notes from stabbur over HTTP. It used to sit in
        // this Promise.all unguarded, so with stabbur unavailable the whole
        // console answered
        //   500 {"error":"stabbur pull failed: 503 SERVICE UNAVAILABLE"}
        // — the exact cascade zone-isolation exists to remove, and a direct
        // contradiction of its own spec. Found by independent review, which
        // stopped stabbur and looked, rather than by reading the dependency
        // table that claimed builder tolerates it.
        //
        // The forecast is ONE panel. Everything else on this page — the run
        // slot, the integrity banner, the active logic bundle — comes from
        // builder's own database and is unaffected by stabbur being down.
        let forecastError = null;
        const forecastOrNull = runForecast(pool, config).catch((err) => {
          forecastError = err;
          console.error(`[mjolnir-builder] forecast unavailable: ${err.message}`);
          return null;
        });
        const [forecastRaw, jobs, activeLogicBundle] = await Promise.all([
          forecastOrNull,
          recentBuildJobs(pool),
          getActiveMeta(pool),
        ]);
        const forecast = forecastRaw || emptyForecast(forecastError?.message);
        const [deckMeta, shipOrders, integrity, runState] = await Promise.all([
          loadDeckMeta(pool, forecast.byDeck.map((d) => d.deckCode)),
          loadShipOrders(pool, forecast),
          // D-FA4: read-only, builder's own database — it must still render
          // when the stabbur pull above has already failed, so it is NOT
          // behind the forecast's degraded fallback.
          checkOccurrenceIntegrity(pool),
          // D-SS6: the run slot is derived from `build_jobs`/`job_logs`, so
          // a plain load reports a scheduled run nobody watched, and a run
          // already executing puts the page in progress with no POST (4.7).
          describeLastRun(pool, { jobs }),
        ]);
        // AP5: the most recent SUCCESSFUL build — only that build's own
        // audio changes are "this publish" for the marker (a build that
        // failed never shipped anything, so it cannot be the build that
        // rewrote a card's audio).
        const latestBuildId = jobs.find((j) => j.status === "succeeded")?.build_id || null;
        const audioByCard = await getCardAudioState(pool, cardIdsInView(forecast, shipOrders));
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
        return res.end(
          renderShipStripsPage({ forecast, deckMeta, shipOrders, activeLogicBundle, integrity, runState, audioByCard, latestBuildId })
        );
      }

      // D-SS6 (4.1): the run slot's own endpoint — the most recent run's
      // derived state plus the running job's narration tail. Polled only
      // while a run is live; it is narration, not truth, and the result it
      // reports comes from the stored row either way.
      if (req.method === "GET" && url.pathname === "/builder/api/run-status") {
        return sendJson(res, 200, await describeLastRun(pool));
      }

      // 3.11: one card's preview markup, rendered by the shared capability
      // from the extractor's style map. `getCardPreviewData` RETHROWS on a
      // failed extraction and that loudness is preserved here — a preview
      // built on invented values is worse than no preview.
      if (req.method === "GET" && url.pathname === "/builder/api/card-preview") {
        const cardId = url.searchParams.get("card");
        if (!cardId) return sendJson(res, 400, { error: "card is required" });
        const content = (await getAllCardContent(pool)).get(cardId);
        if (!content) return sendJson(res, 404, { error: "no stored content for this card", detail: cardId });
        let previewData;
        try {
          previewData = getCardPreviewData(config.baseFolderDir);
        } catch (err) {
          return sendJson(res, 503, {
            error: "the bundle style extractor failed",
            detail: `${err.message} — fix tool/src/extractCardStyle.js; refusing to render a guessed-at card`,
          });
        }
        // `hasAudioFile` only drives the preview's gutter speaker marker,
        // and the drawer hides the gutter — passed false rather than
        // guessed at from a blob path builder does not index.
        return sendJson(res, 200, {
          html: cardPreviewInlineHtml(cardId, content, false, previewData.style, previewData.symbols),
        });
      }
      // Task 4.15: triggers 4.2-4.12 immediately, independent of the
      // schedule. AP1/AP-05: an operator-requested publish is unconditional
      // — `force: true` bypasses the four triggers entirely, matching
      // "Publish now" always running even with nothing changed.
      if (req.method === "POST" && url.pathname === "/builder/api/publish") {
        const grammarRuleLookup = await buildGrammarRuleLookup({ baseUrl: config.stabburBaseUrl, authToken: config.internalToken });
        const result = await runPublish(pool, { ...config, grammarRuleLookup, force: true, log: makeDbLogger(pool) });
        return sendJson(res, 200, result);
      }

      if (req.method === "GET" && url.pathname === "/builder/schedule") {
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
        return res.end(renderSchedulePage(await getSchedule(pool)));
      }
      if (req.method === "POST" && url.pathname === "/builder/api/schedule") {
        const schedule = await readJson(req);
        await setSchedule(pool, schedule);
        return sendJson(res, 200, { ok: true });
      }

      // ---- Audio (AP4) ----
      if (req.method === "GET" && url.pathname === "/builder/audio") {
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
        return res.end(renderAudioPage(await getLoudnessRule(pool)));
      }
      if (req.method === "GET" && url.pathname === "/builder/api/audio/rule") {
        return sendJson(res, 200, await getLoudnessRule(pool));
      }
      // task 6.2/AP-11: saved rule, read fresh by every later publish and
      // every later Measure — no process restart needed.
      if (req.method === "POST" && url.pathname === "/builder/api/audio/rule") {
        const body = await readJson(req);
        try {
          const rule = await setLoudnessRule(pool, body);
          return sendJson(res, 200, rule);
        } catch (err) {
          return sendJson(res, 400, { error: err.message });
        }
      }
      // task 6.3: read-only — measures every published card's audio against
      // the CURRENT stored rule and writes nothing (AP-21).
      if (req.method === "GET" && url.pathname === "/builder/api/audio/measure") {
        const rule = await getLoudnessRule(pool);
        // Server-sent events, flushed BEFORE any blob work starts (design D1):
        // a buffered response would reproduce the very "silent for minutes"
        // symptom this fixes. `text/event-stream` is the one content type the
        // gateway's `encode gzip` never buffers.
        res.writeHead(200, {
          "Content-Type": "text/event-stream; charset=utf-8",
          "Cache-Control": "no-cache, no-transform",
          "X-Accel-Buffering": "no",
          Connection: "keep-alive",
        });
        res.flushHeaders();
        const send = (rec) => {
          if (!res.writableEnded && !res.destroyed) res.write(`data: ${JSON.stringify(rec)}\n\n`);
        };
        // A client that went away stops the pass at the next card; and one
        // pass at a time (a second request while one runs is refused).
        let aborted = false;
        res.on("close", () => { aborted = true; });
        if (measureInFlight) {
          send({ type: "error", error: "a measure pass is already running" });
          return res.end();
        }
        measureInFlight = true;
        send({ type: "progress", phase: "fetch", done: 0, total: 0 });
        try {
          const result = await measureExistingCards(pool, {
            ...config,
            rule,
            onProgress: (p) => {
              if (aborted) throw new Error("client disconnected");
              send({ type: "progress", ...p });
            },
          });
          send({ type: "result", result });
        } catch (err) {
          if (!aborted) console.error(err);
          send({ type: "error", error: err.message });
        } finally {
          measureInFlight = false;
        }
        return res.end();
      }
      // The append-only lift log, grouped by build, newest build first.
      if (req.method === "GET" && url.pathname === "/builder/api/audio/log") {
        const builds = await readLiftLog(pool);
        const cardIds = [...new Set(builds.flatMap((b) => b.entries.map((e) => e.cardId)))];
        const content = cardIds.length ? await getAllCardContent(pool) : new Map();
        for (const b of builds) for (const e of b.entries) e.noteText = stripHtml(content.get(e.cardId)?.N || "");
        return sendJson(res, 200, builds);
      }
      // task 6.6/AP-25: applying is just running the publish pipeline with
      // the (already-saved) rule in effect — the SAME derivation Measure
      // just showed, not a second mechanism that could disagree with it.
      // Every card with audio is re-derived; only the ones below the floor
      // actually change, which is exactly the set Measure listed.
      if (req.method === "POST" && url.pathname === "/builder/api/audio/apply") {
        const grammarRuleLookup = await buildGrammarRuleLookup({ baseUrl: config.stabburBaseUrl, authToken: config.internalToken });
        const result = await runPublish(pool, { ...config, grammarRuleLookup, force: true, log: makeDbLogger(pool) });
        return sendJson(res, 200, result);
      }
      // task 6.5/AP-23: before/after playback for the Measure listing.
      // Plain bytes, read-only — the derived "after" file already exists on
      // disk (Measure wrote it deriving the comparison), and the "before"
      // file is whatever is already published or originally stored.
      if (req.method === "GET" && url.pathname === "/builder/api/audio/blob") {
        const sha = url.searchParams.get("sha");
        if (!sha || !/^[0-9a-f]{64}$/.test(sha)) return sendJson(res, 400, { error: "sha is required and must be a sha256 hex digest" });
        const blobPath = path.join(config.dataDir, "blob", sha);
        if (!fs.existsSync(blobPath)) return sendJson(res, 404, { error: "no such blob on disk yet — measure or publish first" });
        const bytes = fs.readFileSync(blobPath);
        res.writeHead(200, { "Content-Type": "audio/mpeg", "Content-Length": bytes.length });
        return res.end(bytes);
      }

      if (req.method === "GET" && url.pathname === "/builder/logs") {
        const jobId = url.searchParams.get("job");
        const [jobs, selectedJob, noOpTicks] = await Promise.all([
          recentBuildJobs(pool),
          jobId ? getBuildJob(pool, Number(jobId)) : null,
          recentNoOpTicks(pool),
        ]);
        const logLines = selectedJob ? await jobLogLines(pool, selectedJob.id) : [];
        res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
        return res.end(renderLogsPage(jobs, selectedJob, logLines, noOpTicks));
      }

      res.writeHead(404, { "Content-Type": "text/plain" });
      res.end("not found");
    } catch (err) {
      console.error(err);
      sendJson(res, 500, { error: err.message });
    }
  });
}
