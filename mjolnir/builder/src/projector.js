// Pure, stateless note -> card projection (tun/docs/03-data-model.md, "The
// five note/card types"). Never reads or writes anything; same input always
// produces the same `{N, E, X, A}` + occurrence set.
//
// Shapes come from stabbur's read API as of D172/D173/D175: meaning lives in
// `senses`, `lemma` became `headword`, word notes carry `variants` and serve
// `translations: []`, and the old flat `examples` list is gone. The
// projection below is `projector-senses-model` (batch `stabbur-ui-review`),
// decided with the operator against `mockups/card-projections.html`.
//
// The device renders only a small set of tags (`div`, `p`, `b`, `i`, `span`,
// `br`, `a`) and the stock class set — in particular there is NO `<table>`,
// which is why the participle and variant tables below are `flex` rows of
// `width` cells.


// One line per LANGUAGE, that language's values joined by " / "
// (projector-translation-langs D1). stabbur stores translations as separate
// rows and splits slash-joined values into more of them, so a note can carry
// several values for one language; rendering each on its own line would turn
// "hurry / rush" into two lines on the card. Languages keep the order in
// which they first appear in the note, and values keep their stored order,
// so the card reads the way the editor does.
//
// Used by listening, pronunciation and grammar only. Word and expression
// notes build E from senses instead (PS3).
function translationsHtml(note) {
  const byLang = new Map();
  for (const t of note.translations || []) {
    // A row with no language is not dropped: it groups under its own key.
    const key = t.lang || "";
    if (!byLang.has(key)) byLang.set(key, []);
    byLang.get(key).push(t.text);
  }
  const lines = [...byLang.values()].map((values) => values.join(" / "));
  return `<div class="center">${lines.join("<br>")}</div>`;
}

// PS1. Tones keep the OLD superscript layout: in Poppins a literal `¹` reads
// as an apostrophe, so `¹`/`²` map to the same `sup` divs `'`/`"` always did.
// Legacy rows still carry `'`/`"` and `/…/` or `[…]` wrapping, so both the
// new and the old spelling are accepted and the wrapping is stripped.
function transcriptionHtml(note) {
  if (!note.transcription) return "";
  const map = {
    "¹": '<div class="sup">1</div>',
    "²": '<div class="sup">2</div>',
  };
  const ipa = note.transcription
    .trim()
    .replace(/^[\/\[\]\s]+|[\/\[\]\s]+$/g, "")
    .replace(/[¹²]/g, (char) => map[char]);
  return ipa ? `[&ensp;${ipa} ]` : "";
}

// `filter(Boolean)` is not defensive clutter: ONE malformed note must never
// fail the whole publish (D-F1), which is exactly the class of bug the `{}`
// inflections crash belonged to.
const senses = (note) => (Array.isArray(note.senses) ? note.senses.filter(Boolean) : []);

// stabbur stores a complement with its own parentheses; the projection adds
// its own, so the stored ones come off first.
function stripParens(str) {
  return str.trim().replace(/^\(\s*/, "").replace(/\s*\)$/, "");
}

// PS3 says "languages in the sense's stored order". That turns out to be
// unexpressible: stabbur stores `definition` as Postgres JSONB, which does
// NOT preserve insertion order — for two-letter keys it comes back
// alphabetical, so `de` always precedes `en`. The mockup the operator
// accepted ran over a plain JS object literal and so showed
// `big / large / great / groß`; the real system would have shipped
// `groß / big / large / great` on every mixed-language card.
//
// So the order is made explicit instead of inherited from the storage layer:
// Norwegian, then English, then German, then anything else alphabetically.
// That reproduces the accepted rendering and is at least deterministic,
// which "stored order" never actually was.
function orderedDefinitionValues(definition, order) {
  if (!definition) return [];
  const allowed = new Set(order);
  const ranked = Object.keys(definition)
      .filter((key) => allowed.has(key))
      .sort((a, b) => order.indexOf(a) - order.indexOf(b));

  return ranked.flatMap((key) => [definition[key]].flat());
}

// PS3. One line per sense, ALWAYS numbered — even with a single sense, so the
// E numbers and the X paragraph numbers are the same numbers.
function senseLines(note) {
  return senses(note).map((sense, i) => {
    const values = orderedDefinitionValues(sense.definition, ["nb", "no"]).filter((v) => v && String(v).trim());
    const complement =
      sense.complement && sense.complement.trim()
        ? `<span class="italic darkBlue">(${stripParens(sense.complement)})</span> `
        : "";
    // `—` keeps a definition-less sense on the page so its number still lines
    // up with its examples on X.
    return `${i + 1}. ${complement}${values.length ? values.join(" / ") : "—"}`;
  });
}

// PS4.1. Norwegian sentences only — the operator dropped example translations
// from the card. A sense with no examples gets no paragraph and does NOT
// shift the numbers of the senses after it. Each paragraph shows the sense's
// English/German definitions right after its number, followed by the examples,
// and for word notes appends each variant as a centered block.
function examplesBlocks(note) {
  const paragraphs = [];
  senses(note).forEach((sense, i) => {
    const examples = Array.isArray(sense.examples) ? sense.examples : [];
    // The sentences are collected BEFORE the paragraph is committed, so a
    // sense whose examples all lack `nb` is skipped rather than rendered as a
    // bare dangling number.
    const sentences = examples.map((ex) => ex && ex.nb).filter(Boolean);
    if (!sentences.length) return;

    const defs = orderedDefinitionValues(sense.definition, ["en", "de"]).filter(
        (v) => v && String(v).trim()
    );
    const header = defs.length ? `${defs.join(" / ")}` : "";

    paragraphs.push(`<p>${i + 1}. <i>${header}</i><br>${sentences.join("<br>")}</p>`);
  });
  return paragraphs;
}

// PS2.3 / PS4.3. The lines shown after the headword, per part of speech. The
// infinitive is never repeated and `å`/`har` are never prefixed: stabbur's
// `headword` and slot values already carry them (D173). Participles are NOT
// here — they are their own table on X.
function formLines(pos, inflections) {
  const inf = inflections || {};
  const join = (...xs) => xs.filter(Boolean).join(" ");
  if (pos === "substantiv") return [inf.sg_def, inf.pl_indef, inf.pl_def].filter(Boolean);
  if (pos === "adjektiv") return [join(inf.nøytrum, inf.flertall), join(inf.komparativ, inf.superlativ)].filter(Boolean);
  if (pos === "verb") return [inf.presens, inf.preteritum, inf.perfektum].filter(Boolean);
  if (pos === "adverb") return [join(inf.komparativ, inf.superlativ)].filter(Boolean);
  return [];
}


// PS4.2
function participleBlock(note) {
  if (note.pos !== "verb") return "";
  const inf = note.inflections || {};

  const singleLines = ["presens_partisipp", "perfektum_partisipp"]
      .map((slot) => inf[slot])
      .filter(Boolean);

  const pairParts = ["perfektum_partisipp_nøytrum", "perfektum_partisipp_flertall"]
      .map((slot) => inf[slot])
      .filter(Boolean);

  const lines = [...singleLines];
  if (pairParts.length) {
    lines.push(pairParts.join(" "));
  }

  if (!lines.length) return "";
  return `<p class="darkBlue">${centerLines(lines)}</p>`;
}

function variantCenterBlock(pos, variant) {
  const forms = formLines(pos, variant.inflections);
  const lines = [variant.headword, ...forms].filter(Boolean);
  return centerLines(lines);
}

// PS4.3. One row per alternative spelling: its headword, then its own forms
// read with the NOTE's part of speech.
function variantshBlocks(note) {
  const variants = Array.isArray(note.variants) ? note.variants.filter(Boolean) : [];
  if (!variants.length) return "";
  return `<p class="blue">${variants
    .map((v) => variantCenterBlock(note.pos, v))
    .join("<br>")}</p>`;
}


function leftLines(lines) {
  return lines.length ? `<div>${lines.join("<br>")}</div>` : "";
}

function centerLines(lines) {
  return lines.length ? `<div class="center">${lines.join("<br>")}</div>` : "";
}

function leftBlocks(blocks) {
  const kept = blocks.filter(Boolean);
  return kept.length ? `<div class="left">${kept.join("")}</div>` : "";
}

// `grammarRuleLookup(id) => { title, html } | undefined` — optional. stabbur's
// p4-notes read API (D-N4) returns only `grammar_rule_id`, not the rule's
// content; no endpoint to fetch it exists yet in that contract (checked:
// neither notes-read-api nor any other p4-notes spec exposes one). Until
// that's added, `type=grammar` notes project with the rule id as a visible
// placeholder rather than failing the whole run — flagged in
// `openspec/changes/p4-builder/tasks.md` task 4.6 as a real cross-repo gap,
// not a silent guess.
function grammarRuleHtml(note, grammarRuleLookup) {
  const rule = grammarRuleLookup ? grammarRuleLookup(note.grammar_rule_id) : undefined;
  if (rule) return `<div class="center"><b class="bold">${rule.title}</b></div><div class="left">${rule.html}</div>`;
  return `<div class="center">[grammar rule ${note.grammar_rule_id} — content not yet available from stabbur]</div>`;
}

const PROJECTORS = {
  // D91: word/expression's occurrence set drops `N` — the word is never
  // quizzed text-first, it only ever appears on reveal. The `N` *content*
  // field is unchanged; only the occurrence/quiz list shrinks.
  word: (note) => {
    // PS2. The headword is used verbatim — never rebuilt from `article` plus
    // text, which is what produced "en en tank" once stabbur started storing
    // the article inside the headword.
    const headword = (note.headword && note.headword.trim()) || note.text;
    const lines = [];
    const ipa = transcriptionHtml(note);
    if (ipa) lines.push(`<div class="supWrap">${ipa}</div>`);
    lines.push(headword);
    // `{}` or null inflections give the headword alone instead of throwing,
    // which is what the old `ensurePrefix` path did on a verb note.
    lines.push(...formLines(note.pos, note.inflections));
    return {
      N: centerLines(lines),
      E: leftLines(senseLines(note)),
      X: leftBlocks([...examplesBlocks(note), participleBlock(note), variantsBlocks(note)]),
      A: "N",
      occurrences: ["A", "E"],
    };
  },
  expression: (note) => {
    const lines = senseLines(note);
    // PS3: an expression's own translations trail the senses as one
    // UNnumbered line.
    const translations = (note.translations || []).map((t) => t.text).filter(Boolean);
    if (translations.length) lines.push(translations.join(" / "));
    return {
      N: `<div class="center">${note.text}</div>`,
      E: centerLines(lines),
      X: leftBlocks(examplesBlocks(note)),
      A: "N",
      occurrences: ["A", "E"],
    };
  },
  listening: (note) => ({
    N: `<div class="center">${note.text}<br><div class="lg arialFont supWrap">${transcriptionHtml(note)}</div></div>`,
    E: translationsHtml(note),
    X: "",
    A: "N",
    occurrences: ["A"],
  }),
  pronunciation: (note) => ({
    N: `<div class="center">Read out:<br><span class="lg">${note.text}</span></div>`,
    E: `<div class="center"><div class="lg arialFont supWrap">${transcriptionHtml(note)}</div></div>`,
    X: "",
    A: "E",
    occurrences: ["N"],
  }),
  grammar: (note, { grammarRuleLookup } = {}) => ({
    N: `<div class="center">${note.text}</div>`,
    E: translationsHtml(note),
    X: grammarRuleHtml(note, grammarRuleLookup),
    A: "E",
    occurrences: ["N"],
  }),
};

export const NOTE_TYPES = Object.keys(PROJECTORS);

export function project(note, opts = {}) {
  const projector = PROJECTORS[note.type];
  if (!projector) {
    throw new Error(`no projector for note type "${note.type}" (expected one of ${NOTE_TYPES.join(", ")})`);
  }
  return projector(note, opts);
}
