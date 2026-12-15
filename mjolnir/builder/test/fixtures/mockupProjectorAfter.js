// COPIED VERBATIM from `openspec/changes/projector-senses-model/mockups/projectorAfter.js`,
// the operator-accepted reference for that change (2026-12-15). It lives here
// because `projector.test.js` asserts the shipped projector still reproduces it
// byte for byte, and the change folder moves under `archive/` once archived.
// PROPOSED projector for stabbur's new note shape (mockup only).
// opts: { o1, o2, o3, o4 } each "A" | "B" (default "A").

const DEF = { o1: "A", o2: "A", o3: "A", o4: "A", comp: "C1" };

// Operator 2026-12-15: keep the old superscript mapping, it reads better on
// device. New-style ¹/² map like the legacy '/" did.
function ipaHtml(transcription) {
  if (!transcription) return "";
  const map = { "'": '<div class="sup">1</div>', '"': '<div class="sup">2</div>', "¹": '<div class="sup">1</div>', "²": '<div class="sup">2</div>' };
  const ipa = transcription.trim().replace(/^[\/\[\]\s]+|[\/\[\]\s]+$/g, "").replace(/['"¹²]/g, (c) => map[c]);
  return ipa ? `[&ensp;${ipa} ]` : "";
}

const senses = (note) => (Array.isArray(note.senses) ? note.senses : []);
// O1-B: no numbers when exactly one sense
const numbered = (note, o) => !(o.o1 === "B" && senses(note).length === 1);
const num = (note, o, i) => (numbered(note, o) ? `${i + 1}. ` : "");

function stripParens(s) {
  return s.trim().replace(/^\(\s*/, "").replace(/\s*\)$/, "");
}

function complementBracket(note, o) {
  const parts = [];
  senses(note).forEach((s, i) => {
    if (s.complement && s.complement.trim()) parts.push(num(note, o, i) + stripParens(s.complement));
  });
  return parts.length ? ` [${parts.join(" ")}]` : "";
}

const COMP_STYLE = { C1: "royalRed", C2: "italic darkBlue" };
function senseLines(note, o) {
  return senses(note).map((s, i) => {
    const vals = Object.values(s.definition || {}).flat().filter((v) => v && String(v).trim());
    const c = s.complement && s.complement.trim() ? `<span class="${COMP_STYLE[o.comp]}">(${stripParens(s.complement)})</span> ` : "";
    return num(note, o, i) + c + (vals.length ? vals.join(" / ") : "—");
  });
}

function exampleTranslation(ex) {
  return [ex.en, ex.de].filter(Boolean).join(" / ");
}

function exampleLines(list, o) {
  const out = [];
  for (const ex of list) {
    out.push(ex.nb);
    if (o.o2 === "B") {
      const t = exampleTranslation(ex);
      if (t) out.push(`<span class="italic">${t}</span>`);
    }
  }
  return out;
}

function examplesBlock(note, o) {
  const paras = [];
  senses(note).forEach((s, i) => {
    const ex = Array.isArray(s.examples) ? s.examples : [];
    if (!ex.length) return;
    paras.push(`<p>${num(note, o, i)}${exampleLines(ex, o).join("<br>")}</p>`);
  });
  if (o.o3 === "B" && Array.isArray(note.unsorted_examples) && note.unsorted_examples.length) {
    paras.push(`<p>${exampleLines(note.unsorted_examples, o).join("<br>")}</p>`);
  }
  return paras;
}

// The forms shown after the headword, per POS — the same grouping the
// current projector uses (infinitiv never repeated: the headword is it).
function formLines(pos, inf) {
  inf = inf || {};
  const j = (...xs) => xs.filter(Boolean).join(" ");
  if (pos === "substantiv") return [inf.sg_def, inf.pl_indef, inf.pl_def].filter(Boolean);
  if (pos === "adjektiv") return [j(inf.nøytrum, inf.flertall), j(inf.komparativ, inf.superlativ)].filter(Boolean);
  if (pos === "verb") return [inf.presens, inf.preteritum, inf.perfektum].filter(Boolean);
  if (pos === "adverb") return [j(inf.komparativ, inf.superlativ)].filter(Boolean);
  return [];
}

const PARTICIPLES = [
  ["presens_partisipp", "pres. part."],
  ["perfektum_partisipp", "perf. part."],
  ["perfektum_partisipp_nøytrum", "perf. part. n."],
  ["perfektum_partisipp_flertall", "perf. part. pl."],
];

function participleBlock(note, o) {
  if (note.pos !== "verb") return "";
  const inf = note.inflections || {};
  const rows = PARTICIPLES.filter(([k]) => inf[k]);
  if (!rows.length) return "";
  if (o.o4 === "B") {
    const pres = inf.presens_partisipp;
    const perf = [inf.perfektum_partisipp, inf.perfektum_partisipp_nøytrum, inf.perfektum_partisipp_flertall].filter(Boolean);
    const lines = [];
    if (pres) lines.push(`<span class="sup darkBlue">pres. part.</span> ${pres}`);
    if (perf.length) lines.push(`<span class="sup darkBlue">perf. part.</span> ${perf.join(" · ")}`);
    return `<p>${lines.join("<br>")}</p>`;
  }
  return `<p>${rows
    .map(([k, label]) => `<div class="flex"><div class="width darkBlue">${label}</div><div class="width">${inf[k]}</div></div>`)
    .join("")}</p>`;
}

function variantsBlock(note, o) {
  const vs = Array.isArray(note.variants) ? note.variants : [];
  if (!vs.length) return "";
  if (o.o4 === "B") {
    return `<p>${vs
      .map((v) => `<span class="sup darkBlue">var.</span> ${[v.headword, ...formLines(note.pos, v.inflections)].join(" · ")}`)
      .join("<br>")}</p>`;
  }
  return `<p>${vs
    .map((v) => `<div class="flex">${[v.headword, ...formLines(note.pos, v.inflections)].map((c) => `<div class="width">${c}</div>`).join("")}</div>`)
    .join("")}</p>`;
}

function translationsLine(note) {
  const t = (note.translations || []).map((x) => x.text).filter(Boolean);
  return t.length ? t.join(" / ") : "";
}

function centerLines(lines) {
  return lines.length ? `<div class="center">${lines.join("<br>")}</div>` : "";
}

// listening/pronunciation/grammar: current projector, new transcription rule.
function translationsHtmlOld(note) {
  const byLang = new Map();
  for (const t of note.translations || []) {
    const key = t.lang || "";
    if (!byLang.has(key)) byLang.set(key, []);
    byLang.get(key).push(t.text);
  }
  return `<div class="center">${[...byLang.values()].map((v) => v.join(" / ")).join("<br>")}</div>`;
}

const PROJECTORS = {
  word: (note, o) => {
    const hw = (note.headword && note.headword.trim()) || note.text;
    const n = [];
    const ipa = ipaHtml(note.transcription);
    if (ipa) n.push(`<div class="supWrap">${ipa}</div>`);
    n.push(hw);
    n.push(...formLines(note.pos, note.inflections));
    const x = [...examplesBlock(note, o), participleBlock(note, o), variantsBlock(note, o)].filter(Boolean);
    return {
      N: centerLines(n),
      E: centerLines(senseLines(note, o)),
      X: x.length ? `<div class="left">${x.join("")}</div>` : "",
      A: "N",
      occurrences: ["A", "E"],
    };
  },
  expression: (note, o) => {
    const e = senseLines(note, o);
    const t = translationsLine(note);
    if (t) e.push(t);
    const x = examplesBlock(note, o);
    return {
      N: `<div class="center">${note.text}</div>`,
      E: centerLines(e),
      X: x.length ? `<div class="left">${x.join("")}</div>` : "",
      A: "N",
      occurrences: ["A", "E"],
    };
  },
  listening: (note) => ({
    N: `<div class="center">${note.text}<br><div class="lg arialFont supWrap">${ipaHtml(note.transcription)}</div></div>`,
    E: translationsHtmlOld(note),
    X: "",
    A: "N",
    occurrences: ["A"],
  }),
  pronunciation: (note) => ({
    N: `<div class="center">Read out:<br><span class="lg">${note.text}</span></div>`,
    E: `<div class="center"><div class="lg arialFont supWrap">${ipaHtml(note.transcription)}</div></div>`,
    X: "",
    A: "E",
    occurrences: ["N"],
  }),
};

export function projectAfter(note, opts = {}) {
  const o = { ...DEF, ...opts };
  const p = PROJECTORS[note.type];
  if (!p) throw new Error(`no projector for ${note.type}`);
  return p(note, o);
}
