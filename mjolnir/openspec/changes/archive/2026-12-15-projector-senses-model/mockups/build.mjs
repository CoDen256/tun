// Builds card-projections.html: a flat list of sample cards that opens the
// hub's REAL card-preview popup (cardPreviewPopup.js markup/CSS/script, the
// real render/popup/drawer engines) as a static file.
import fs from "node:fs";
import path from "node:path";
import { project } from "/home/dchernyshov/tun/mjolnir/builder/src/projector.js";
import { renderCardFace, cardFontFaceCss } from "/home/dchernyshov/tun/mjolnir/hub/src/cardRenderer.js";
import { getCardPreviewData } from "/home/dchernyshov/tun/mjolnir/hub/src/cardPreviewStyle.js";
import {
  cardPreviewPopupStyleBlock,
  cardPreviewPopupMarkupHtml,
  cardPreviewPopupClientScript,
} from "/home/dchernyshov/tun/mjolnir/hub/src/cardPreviewPopup.js";
import { STYLE } from "/home/dchernyshov/tun/libs/jsservice/layout.js";
import { NOTES, toOldShape } from "./notes.js";
import { projectAfter } from "./projectorAfter.js";

const HERE = path.dirname(new URL(import.meta.url).pathname);
const BASE = "/home/dchernyshov/tun/mjolnir/base/smali.mjolnir.merged";
const HUB = "/home/dchernyshov/tun/mjolnir/hub/src";

const { style, symbols, usage } = getCardPreviewData(BASE);

const fontCss = cardFontFaceCss(style, (file) => {
  const b = fs.readFileSync(`${BASE}/assets/fonts/${file}`);
  return `data:font/ttf;base64,${b.toString("base64")}`;
});

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const strip = (h) => String(h || "").replace(/<br\s*\/?>/g, " ⏎ ").replace(/<\/(p|div)>/g, " ").replace(/<[^>]+>/g, "").replace(/&ensp;/g, " ").replace(/\s+/g, " ").trim();

function warningsFor(c) {
  const seen = new Map();
  for (const f of ["N", "E", "X"]) {
    for (const w of renderCardFace(c[f], style, { width: 375, height: 812, theme: "dark" }).warnings) {
      const k = `${w.kind} ${w.node}${w.family ? ` (${w.family})` : ""}${w.prop ? ` ${w.prop}` : ""}`;
      seen.set(k, (seen.get(k) || 0) + 1);
    }
  }
  return [...seen].map(([k, n]) => `${k} ×${n}`);
}

const cards = [];
const rows = [];
function add(slug, note, label, p) {
  const id = `${slug} · ${label}`;
  const occ = (p.occurrences || []).map((letter) => ({ letter, status: "shipped" }));
  const card = { key: id, id, D: label, N: p.N, E: p.E, X: p.X, A: p.A || "N", occurrences: occ, audioUrl: "", audioAvailable: false, hasAudio: false };
  cards.push(card);
  rows.push({ note, label, card, warnings: warningsFor(card), error: p.error });
}

for (const { slug, note, show } of NOTES) {
  let before;
  try {
    before = project(toOldShape(note));
  } catch (e) {
    const msg = `${e.name}: ${e.message}`;
    before = { N: `<div class="center"><span class="red">projector crashed</span><br>${esc(msg)}</div>`, E: "", X: "", A: "N", occurrences: [], error: msg };
  }
  add(slug, note, "BEFORE", before);
  for (const s of show || [{ label: "AFTER", opts: {} }]) add(slug, note, s.label, projectAfter(note, s.opts));
}

// Engines as data: URL modules (stand-ins for hub's three static routes).
// Classic-script IIFEs instead of data: URL modules: the artifact host's CSP
// blocks dynamic import() of data: URLs, which left the popup dead.
const iife = (file, key) => {
  const src = fs.readFileSync(`${HUB}/${file}`, "utf8");
  const names = [...src.matchAll(/^export\s+(?:function|const|let)\s+([A-Za-z_$][\w$]*)/gm)].map((m) => m[1]);
  const body = src.replace(/^export\s+/gm, "").replace(/<\/script/gi, "<\\/script");
  return `window.__ENG_${key} = (function () {\n${body}\nreturn { ${names.join(", ")} };\n})();`;
};
const engineScripts = [iife("cardRenderer.js", "render"), iife("cardPreviewEngine.js", "popup"), iife("cardPreviewDrawer.js", "drawer")].join("\n");

let client = cardPreviewPopupClientScript();
for (const [route, key] of [["render-engine", "render"], ["popup-engine", "popup"], ["drawer-engine", "drawer"]]) {
  const needle = `import('/mjolnir/cards/${route}.js')`;
  if (!client.includes(needle)) throw new Error(`popup client script no longer contains ${needle}`);
  client = client.replace(needle, `Promise.resolve(window.__ENG_${key})`);
}

const tableRows = rows
  .map((r, i) => {
    const n = r.note;
    const first = i === 0 || rows[i - 1].note !== n;
    const head = first
      ? `<tr class="grp"><td colspan="5"><b>${esc(n.headword || n.text)}</b> <span class="meta">${esc(n.type)}${n.pos ? " · " + esc(n.pos) : ""}</span></td></tr>`
      : "";
    const lbl = r.label === "BEFORE" ? `<span class="tag before">BEFORE</span>` : `<span class="tag after">${esc(r.label.replace(/^AFTER · ?/, "") || "AFTER")}</span>`;
    const warn = r.error ? `<span class="err">${esc(r.error)}</span>` : r.warnings.map((w) => `<span class="w">${esc(w)}</span>`).join(" ");
    return `${head}<tr class="crow" data-i="${i}" tabindex="0"><td>${lbl}</td><td class="f">${esc(strip(r.card.N))}</td><td class="f">${esc(strip(r.card.E))}</td><td class="f">${esc(strip(r.card.X))}</td><td class="wcell">${warn}</td></tr>`;
  })
  .join("\n");

const html = `<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Card projections</title>
<style>${STYLE}</style>
<style>${fontCss}</style>
<style>${cardPreviewPopupStyleBlock()}</style>
<style>
body { margin: 0; }
.mock { padding: 16px; max-width: 1200px; margin: 0 auto; overflow-x: hidden; }
.mock h1 { font-size: 16px; margin: 0 0 12px; }
.mock table { width: 100%; border-collapse: collapse; font-size: 12.5px; table-layout: fixed; }
.mock col.c-l { width: 120px; } .mock col.c-w { width: 200px; }
.mock td { padding: 5px 8px; border-bottom: 1px solid var(--border-soft, var(--border)); vertical-align: top; }
.mock tr.grp td { padding-top: 16px; border-bottom: 1px solid var(--border); font-size: 14px; }
.mock .meta { color: var(--text-faint); font-size: 12px; font-weight: 400; }
.mock tr.crow { cursor: pointer; }
.mock tr.crow:hover td { background: var(--bg-elevated); }
.mock td.f { color: var(--text-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mock .tag { font-size: 11px; font-weight: 700; padding: 1px 7px; border-radius: 999px; white-space: nowrap; }
.mock .tag.before { background: var(--border); color: var(--text-dim); }
.mock .tag.after { background: var(--accent-soft); color: var(--accent-text); }
.mock .wcell { font-size: 11px; color: var(--warn); }
.mock .wcell .w { display: block; }
.mock .wcell { max-width: 200px; overflow-wrap: anywhere; }
.mock .err { color: var(--err); }
@media (max-width: 700px) {
  .mock col.c-l { width: 96px; } .mock col.c-w { width: 0; }
  .mock td.wcell { visibility: hidden; padding: 0; }
}
</style>
</head>
<body>
<div class="mock">
<h1>Card projections · BEFORE → AFTER</h1>
<table><colgroup><col class="c-l"><col><col><col><col class="c-w"></colgroup><tbody>
${tableRows}
</tbody></table>
</div>
${cardPreviewPopupMarkupHtml()}
<script>
// Stubs for what hub serves: the engine routes and the settings API.
${engineScripts}
(function () {
  var realFetch = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = function (url, opts) {
    if (String(url).indexOf('/mjolnir/') === 0) return Promise.resolve(new Response(JSON.stringify({ settings: {} }), { status: 200, headers: { 'Content-Type': 'application/json' } }));
    return realFetch ? realFetch(url, opts) : Promise.reject(new Error('no fetch'));
  };
})();
</script>
<script type="application/json" id="cpp-data">${JSON.stringify({ cards: [], style, symbols, usage, defaultDirection: "auto", popupPrefs: null }).replace(/</g, "\\u003c")}</script>
<script>window.MjolnirCardPreviewPopupData = JSON.parse(document.getElementById('cpp-data').textContent);</script>
<script>${client}</script>
<script>
(function () {
  var CARDS = ${JSON.stringify(cards).replace(/</g, "\\u003c")};
  function openAt(i) { if (window.MjolnirCardPreviewPopup) window.MjolnirCardPreviewPopup.open(CARDS, i, { defaultDirection: 'auto' }); }
  var m = /open=([0-9]+)/.exec(location.hash); if (m) setTimeout(function () { openAt(Number(m[1])); }, 50);
  document.querySelectorAll('tr.crow').forEach(function (tr) {
    tr.addEventListener('click', function () { openAt(Number(tr.dataset.i)); });
    tr.addEventListener('keydown', function (e) { if (e.key === 'Enter') openAt(Number(tr.dataset.i)); });
  });
})();
</script>
</body>
</html>`;

const out = path.join(HERE, "card-projections.html");
fs.writeFileSync(out, html);
console.log(out, (html.length / 1e6).toFixed(2) + " MB", cards.length + " cards");
for (const r of rows) console.log(r.card.id.padEnd(32), r.error ? "ERROR " + r.error : r.warnings.join("; "));
