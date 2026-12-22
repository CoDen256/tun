import test from "node:test";
import assert from "node:assert/strict";
import { project, NOTE_TYPES } from "../src/projector.js";
import { fixtureNote } from "./fixtures/stabburNotes.js";
import { NOTES as MOCKUP_ENTRIES } from "./fixtures/mockupNotes.js";

const MOCKUP_NOTES = MOCKUP_ENTRIES.map((entry) => entry.note);

test("projects all five note types without throwing, each with occurrence set + A matching 03-data-model.md's table", () => {
  // D91: word/expression drop "N" from their occurrence set (never
  // quizzed text-first); the N *content* field is unaffected.
  const expected = {
    word: { A: "N", occurrences: ["A", "E"] },
    expression: { A: "N", occurrences: ["A", "E"] },
    listening: { A: "N", occurrences: ["A"] },
    pronunciation: { A: "E", occurrences: ["N"] },
    grammar: { A: "E", occurrences: ["N"] },
  };
  assert.deepEqual(NOTE_TYPES.sort(), Object.keys(expected).sort());

  for (const type of NOTE_TYPES) {
    const note = fixtureNote({ type, grammar_rule_id: type === "grammar" ? "rule-1" : null });
    const card = project(note);
    assert.equal(card.A, expected[type].A, `A for ${type}`);
    assert.deepEqual(card.occurrences, expected[type].occurrences, `occurrences for ${type}`);
    assert.equal(typeof card.N, "string");
    assert.equal(typeof card.E, "string");
    assert.equal(typeof card.X, "string");
  }
});

test("projection is pure: re-running on unchanged input produces identical output", () => {
  const note = fixtureNote({ type: "word" });
  assert.deepEqual(project(note), project(note));
});

test("throws on an unknown note type rather than silently defaulting", () => {
  assert.throws(() => project(fixtureNote({ type: "unknown-type" })), /no projector for note type/);
});

test("grammar projection uses a placeholder when no grammarRuleLookup is given, and the rule's content when it is", () => {
  const note = fixtureNote({ type: "grammar", grammar_rule_id: "rule-1" });
  const withoutLookup = project(note);
  assert.match(withoutLookup.X, /rule-1/);
  assert.match(withoutLookup.X, /not yet available/);

  const withLookup = project(note, { grammarRuleLookup: (id) => (id === "rule-1" ? { title: "Present tense", html: "<p>...</p>" } : undefined) });
  assert.match(withLookup.X, /Present tense/);
});

// ------------------------------------------------------------- PS1: tones --
// The operator rejected a literal `[ ²lyːvə ]`: in Poppins `¹` reads as an
// apostrophe. So the NEW `¹`/`²` map to the same `sup` divs the legacy
// `'`/`"` always did, and both spellings are accepted — the live database
// still holds un-normalised rows.

test("PS1: a new-style tone becomes a sup div inside the supWrap line", () => {
  const note = fixtureNote({ type: "word", pos: "verb", headword: "å lyve", transcription: "²lyːvə", inflections: {} });
  assert.ok(project(note).N.includes('<div class="supWrap">[&ensp;<div class="sup">2</div>lyːvə ]</div>'));
});

// `e5a90e73b` removed the legacy `'`/`"` tone spellings from the projector;
// only the surrounding slashes are still stripped. (Spec drift on the legacy
// spelling is tracked as a backlog item, not fixed here.)
test("PS1: the surrounding slashes are stripped and a new-style tone still maps", () => {
  const note = fixtureNote({ type: "pronunciation", transcription: "/¹kɑːlv/" });
  assert.ok(project(note).E.includes('[&ensp;<div class="sup">1</div>kɑːlv ]'));
});

test("PS1: a multi-word listening transcription keeps its lg arialFont wrapper", () => {
  const note = fixtureNote({ type: "listening", text: "Det regner i dag.", transcription: "deː ²ræɪnər iː ¹dɑːɡ" });
  assert.equal(
    project(note).N,
    '<div class="center">Det regner i dag.<br><div class="lg arialFont supWrap">[&ensp;deː <div class="sup">2</div>ræɪnər iː <div class="sup">1</div>dɑːɡ ]</div></div>',
  );
});

test("PS1: no transcription produces no transcription markup at all", () => {
  const note = fixtureNote({ type: "word", transcription: "", headword: "et hus" });
  assert.ok(!project(note).N.includes("supWrap"));
});

// ---------------------------------------------------------- PS2: word N --

test("PS2: a verb's N is transcription, headword, presens, preteritum, perfektum", () => {
  const note = fixtureNote({
    type: "word",
    pos: "verb",
    text: "lyve",
    headword: "å lyve",
    transcription: "²lyːvə",
    inflections: { presens: "lyver", preteritum: "løy", perfektum: "har løyet", presens_partisipp: "lyvende" },
  });
  assert.equal(
    project(note).N,
    '<div class="center"><div class="supWrap">[&ensp;<div class="sup">2</div>lyːvə ]</div><br>å lyve<br>lyver<br>løy<br>har løyet</div>',
  );
});

// The pre-change projector entered the verb branch and threw in `ensurePrefix`
// on an undefined infinitive — one note shape failing the whole publish.
test("PS2: a verb with empty inflections does not crash and shows the headword alone", () => {
  const note = fixtureNote({ type: "word", pos: "verb", headword: "å ta farvel", transcription: "", inflections: {} });
  assert.equal(project(note).N, '<div class="center">å ta farvel</div>');
});

test("PS2: null inflections also give the headword alone", () => {
  const note = fixtureNote({ type: "word", pos: "verb", headword: "å ta farvel", transcription: "", inflections: null });
  assert.equal(project(note).N, '<div class="center">å ta farvel</div>');
});

test("PS2: an adverb gains its komparativ superlativ line", () => {
  const note = fixtureNote({
    type: "word",
    pos: "adverb",
    headword: "fort",
    transcription: "",
    inflections: { form: "fort", komparativ: "fortere", superlativ: "fortest" },
  });
  assert.equal(project(note).N, '<div class="center">fort<br>fortere fortest</div>');
});

// The old projector rebuilt the headword as `article + text`. Once stabbur
// started storing the article INSIDE `headword` that produced "en en tank".
test("PS2: a noun headword is used verbatim, never rebuilt from the article", () => {
  const note = fixtureNote({
    type: "word",
    pos: "substantiv",
    text: "tank",
    headword: "en tank",
    transcription: "",
    inflections: { article: "en", sg_indef: "tank", sg_def: "tanken", pl_indef: "tanker", pl_def: "tankene" },
  });
  assert.equal(project(note).N, '<div class="center">en tank<br>tanken<br>tanker<br>tankene</div>');
});

test("PS2: an empty headword falls back to the note's text", () => {
  const note = fixtureNote({ type: "word", pos: "preposisjon", text: "på", headword: "  ", transcription: "", inflections: {} });
  assert.equal(project(note).N, '<div class="center">på</div>');
});

test("PS2: an adjektiv is headword, nøytrum flertall, komparativ superlativ", () => {
  const note = fixtureNote({
    type: "word",
    pos: "adjektiv",
    headword: "stor",
    transcription: "",
    inflections: { positiv: "stor", nøytrum: "stort", flertall: "store", komparativ: "større", superlativ: "størst" },
  });
  assert.equal(project(note).N, '<div class="center">stor<br>stort store<br>større størst</div>');
});

test("PS2: a part of speech with no layout shows the headword alone", () => {
  const note = fixtureNote({ type: "word", pos: "preposisjon", headword: "i", transcription: "", inflections: {} });
  assert.equal(project(note).N, '<div class="center">i</div>');
});

test("PS2: complements and participles never appear on N", () => {
  const note = fixtureNote({
    type: "word",
    pos: "verb",
    headword: "å lyve",
    transcription: "",
    inflections: { presens: "lyver", presens_partisipp: "lyvende" },
    senses: [{ definition: { en: ["lie to someone"] }, complement: "(for noen)", examples: [] }],
  });
  const { N } = project(note);
  assert.ok(!N.includes("for noen"), N);
  assert.ok(!N.includes("lyvende"), N);
});

// ------------------------------------------------- PS3: word/expression E --

// E is Norwegian-only (the operator's hand revision); en/de live on the X header.
test("PS3: several senses with a gray-italic complement render their Norwegian definitions", () => {
  const note = fixtureNote({
    type: "word",
    senses: [
      { definition: { nb: ["lyve", "fable"], en: ["lie"] } },
      { definition: { nb: ["si usant til noen"] }, complement: "(for noen)" },
      { definition: { nb: ["juge"] } },
    ],
  });
  assert.equal(
    project(note).E,
    '<div>1. lyve / fable<br>2. <span class="italic darkBlue">(for noen)</span> si usant til noen<br>3. juge</div>',
  );
});

test("PS3: a sense with only en/de definitions and no examples is dropped from E", () => {
  const note = fixtureNote({ type: "word", senses: [{ definition: { de: ["groß"], en: ["big"] } }] });
  assert.equal(project(note).E, "");
});

test("PS3: nb and no both count as Norwegian, nb first; other languages never reach E", () => {
  const note = fixtureNote({ type: "word", senses: [{ definition: { fr: ["grand"], de: ["groß"], nb: ["svær"], no: ["diger"] } }] });
  assert.equal(project(note).E, "<div>1. svær / diger</div>");
});

test("PR-14: a single sense is numbered and its Norwegian list is NOT truncated", () => {
  const note = fixtureNote({ type: "word", senses: [{ definition: { nb: ["stor", "diger"], en: ["big", "large"] } }] });
  assert.equal(project(note).E, "<div>1. stor / diger</div>");
});

test("PS3/PR-12: a sense with examples but no Norwegian definition survives with an em dash", () => {
  const note = fixtureNote({
    type: "word",
    senses: [{ definition: { en: ["first"] }, examples: [{ nb: "Ett." }] }, { definition: { nb: ["to"] } }],
  });
  const card = project(note);
  assert.equal(card.E, "<div>1. —<br>2. to</div>");
  assert.ok(card.X.includes("<p>1. <i>first</i><br>Ett.</p>"), card.X);
});

test("PR-10/11: a sense with neither nb definition nor example is dropped and E and X renumber identically", () => {
  const note = fixtureNote({
    type: "word",
    senses: [
      { definition: { nb: ["en"] }, examples: [{ nb: "Én." }] },
      { definition: { en: ["empty"] }, examples: [] },
      { definition: { nb: ["tre"] }, examples: [{ nb: "Tre." }] },
    ],
  });
  const card = project(note);
  assert.equal(card.E, "<div>1. en<br>2. tre</div>");
  assert.equal(card.X, '<div class="left"><p>1. <i></i><br>Én.</p><p>2. <i></i><br>Tre.</p></div>');
  assert.ok(!card.X.includes("3."), card.X);
});

test("PS3: an expression adds its translations as one unnumbered trailing line", () => {
  const note = fixtureNote({
    type: "expression",
    text: "ta noe med en klype salt",
    senses: [{ definition: { nb: ["ikke ta noe bokstavelig"] } }],
    translations: [{ lang: "en", text: "take something with a pinch of salt" }],
  });
  assert.equal(
    project(note).E,
    '<div class="center">1. ikke ta noe bokstavelig<br>take something with a pinch of salt</div>',
  );
});

test("PS3: a note with no senses has an empty E and is still a card", () => {
  const note = fixtureNote({ type: "word", senses: [] });
  const card = project(note);
  assert.equal(card.E, "");
  assert.ok(card.N.length > 0);
});

// ------------------------------------------------- PS4: word/expression X --

const SAMLE = { definition: { nb: ["samle"] }, examples: [{ nb: "han samler på frimerker" }, { nb: "vi samlet inn penger" }, { nb: "de samles hver fredag" }] };

test("PR-01/02: a word with a single surviving sense shows its first two examples, capitalised and terminated", () => {
  const expected = '<div class="left"><p>1. <i></i><br>Han samler på frimerker.<br>Vi samlet inn penger.</p></div>';
  assert.equal(project(fixtureNote({ type: "word", senses: [SAMLE] })).X, expected);
  // A sense dropped from the card does not count as a second one.
  assert.equal(project(fixtureNote({ type: "word", senses: [SAMLE, { definition: { en: ["empty"] }, examples: [] }] })).X, expected);
});

test("PR-01: a word with two or more surviving senses shows one example per sense", () => {
  const { X } = project(fixtureNote({ type: "word", senses: [SAMLE, { definition: { nb: ["b"] }, examples: [{ nb: "To." }, { nb: "Tre." }] }] }));
  assert.equal(X, '<div class="left"><p>1. <i></i><br>Han samler på frimerker.</p><p>2. <i></i><br>To.</p></div>');
});

test("PR-01: an expression shows one example even with a single sense", () => {
  const { X } = project(fixtureNote({ type: "expression", senses: [SAMLE] }));
  assert.equal(X, '<div class="left"><p>1. <i></i><br>Han samler på frimerker.</p></div>');
});

test("PR-03: a sentence already ending in ? ! . … is not given a second terminator", () => {
  for (const s of ["Samler du på frimerker?", "Stopp!", "Ferdig.", "Og så…", "Hun sa «nei.»"]) {
    const note = fixtureNote({ type: "word", senses: [{ definition: { nb: ["x"] }, examples: [{ nb: s }] }] });
    assert.ok(project(note).X.includes(`<br>${s}</p>`), `${s} -> ${project(note).X}`);
  }
});

test("PS4: an example sentence is capitalised and terminated only in the projection (data untouched)", () => {
  const ex = { nb: "øl er godt" };
  const note = fixtureNote({ type: "word", senses: [{ definition: { nb: ["øl"] }, examples: [ex] }] });
  assert.ok(project(note).X.includes("Øl er godt."));
  assert.equal(ex.nb, "øl er godt");
});

test("PS4: a sense with no examples gets no X paragraph but keeps its place on E", () => {
  const note = fixtureNote({
    type: "word",
    senses: [
      { definition: { nb: ["a"] }, examples: [{ nb: "Én." }] },
      { definition: { nb: ["b"] }, examples: [] },
      { definition: { nb: ["c"] }, examples: [{ nb: "Tre." }] },
    ],
  });
  const card = project(note);
  assert.equal(card.E, "<div>1. a<br>2. b<br>3. c</div>");
  assert.equal(card.X, '<div class="left"><p>1. <i></i><br>Én.</p><p>3. <i></i><br>Tre.</p></div>');
});

test("PR-13: the X header shows only the first en and first de value, en before de", () => {
  const note = fixtureNote({
    type: "word",
    senses: [{ definition: { nb: ["stor", "diger"], en: ["big", "large", "great"], de: ["groß", "riesig"] }, examples: [{ nb: "Huset er stort." }] }],
  });
  const card = project(note);
  assert.equal(card.X, '<div class="left"><p>1. <i>big / groß</i><br>Huset er stort.</p></div>');
  for (const gone of ["large", "great", "riesig"]) assert.ok(!card.X.includes(gone) && !card.E.includes(gone), gone);
});

test("PS4: a sense with only a German definition shows just that on the header", () => {
  const note = fixtureNote({ type: "word", senses: [{ definition: { nb: ["x"], de: ["groß", "riesig"] }, examples: [{ nb: "Hei." }] }] });
  assert.ok(project(note).X.includes("<i>groß</i>"));
});

test("PS4: example translations are not projected", () => {
  const note = fixtureNote({
    type: "word",
    senses: [{ definition: { en: ["tank"] }, examples: [{ nb: "Tanken er full av vann.", en: "The tank is full of water." }] }],
  });
  const { X } = project(note);
  assert.ok(X.includes("Tanken er full av vann."));
  assert.ok(!X.includes("The tank is full of water."), X);
});

test("PS4: unsorted_examples are never projected", () => {
  const note = fixtureNote({
    type: "word",
    senses: [{ definition: { en: ["tank"] }, examples: [] }],
    unsorted_examples: [{ nb: "Han kjøpte en ny tank til akvariet." }],
  });
  assert.equal(project(note).X, "");
});

test("PR-04: the participle block is gone from X; N still carries presens/preteritum/perfektum", () => {
  const note = fixtureNote({
    type: "word",
    pos: "verb",
    headword: "å lyve",
    transcription: "",
    inflections: {
      presens: "lyver", preteritum: "løy", perfektum: "har løyet",
      presens_partisipp: "lyvende", perfektum_partisipp: "løyet",
      perfektum_partisipp_nøytrum: "løyet", perfektum_partisipp_flertall: "løyde",
    },
    senses: [{ definition: { nb: ["lyve"] }, examples: [{ nb: "Han lyver." }] }],
  });
  const card = project(note);
  assert.equal(card.X, '<div class="left"><p>1. <i></i><br>Han lyver.</p></div>');
  for (const gone of ["lyvende", "pres. part.", "perf. part.", "løyde"]) assert.ok(!card.X.includes(gone), gone);
  assert.equal(card.N, '<div class="center">å lyve<br>lyver<br>løy<br>har løyet</div>');
});

test("PS4: variants render as centred blocks after the examples", () => {
  const note = fixtureNote({
    type: "word",
    pos: "verb",
    headword: "å lyve",
    inflections: { presens: "lyver", preteritum: "løy", perfektum: "har løyet" },
    senses: [{ definition: { nb: ["lyve"] }, examples: [{ nb: "Han lyver." }] }],
    variants: [{ headword: "å lyge", inflections: { presens: "lyger", preteritum: "løy", perfektum: "har løyet" } }],
  });
  assert.equal(
    project(note).X,
    '<div class="left"><p>1. <i></i><br>Han lyver.</p><p class="blue"><div class="center">å lyge<br>lyger<br>løy<br>har løyet</div></p></div>',
  );
});

test("PS4: a non-verb never shows participles even if the slots are stored", () => {
  const note = fixtureNote({
    type: "word",
    pos: "substantiv",
    inflections: { sg_def: "huset", presens_partisipp: "nope" },
    senses: [],
  });
  assert.ok(!project(note).X.includes("nope"));
});

test("PS4: an expression has no variant blocks", () => {
  const note = fixtureNote({
    type: "expression",
    text: "ta farvel",
    senses: [{ definition: { en: ["say goodbye"] }, examples: [{ nb: "Vi tok farvel." }] }],
    variants: [{ headword: "nope", inflections: {} }],
  });
  assert.equal(project(note).X, '<div class="left"><p>1. <i>say goodbye</i><br>Vi tok farvel.</p></div>');
});

// ------------------------------------------------ the -et/-a collapse --

const verb = (inflections, extra = {}) =>
  fixtureNote({ type: "word", pos: "verb", headword: "å samle", transcription: "", inflections, senses: [], ...extra });

test("PR-05: samlet/samla and har samlet/har samla collapse, with har once", () => {
  const { N } = project(verb({ presens: "samler", preteritum: "samlet/samla", perfektum: "har samlet/har samla" }));
  assert.equal(N, '<div class="center">å samle<br>samler<br>samlet(-a)<br>har samlet(-a)</div>');
  assert.ok(!N.includes("samla"), N);
});

test("PR-06: the collapse is order-independent", () => {
  const a = project(verb({ preteritum: "samlet/samla", perfektum: "har samlet/har samla" })).N;
  const b = project(verb({ preteritum: "samla/samlet", perfektum: "har samla/har samlet" })).N;
  assert.equal(b, a);
});

test("PR-07: presens is never collapsed", () => {
  assert.ok(project(verb({ presens: "samlet/samla" })).N.includes("<br>samlet/samla"));
});

test("PR-08: an alternative pair that is not -et/-a passes through verbatim", () => {
  assert.ok(project(verb({ preteritum: "fór/farte" })).N.includes("<br>fór/farte"));
});

test("a three-way slot collapses only the pair and keeps the rest", () => {
  assert.ok(project(verb({ preteritum: "samlet/samla/samlade" })).N.includes("<br>samlet(-a)/samlade"));
});

test("PR-09: the collapse reaches a variant's forms", () => {
  const card = project(
    verb({ preteritum: "x" }, {
      senses: [{ definition: { nb: ["s"] }, examples: [{ nb: "Hei." }] }],
      variants: [{ headword: "å samla", inflections: { preteritum: "samlet/samla", perfektum: "har samla/har samlet" } }],
    })
  );
  assert.ok(card.X.includes("å samla<br>samlet(-a)<br>har samlet(-a)"), card.X);
});

test("the collapse does not touch noun or adjective slots", () => {
  const noun = fixtureNote({ type: "word", pos: "substantiv", headword: "x", transcription: "", inflections: { sg_def: "samlet/samla" }, senses: [] });
  assert.ok(project(noun).N.includes("samlet/samla"));
});

test("PS4: no card face ever emits a <table> element", () => {
  for (const note of MOCKUP_NOTES) {
    const card = project(note);
    for (const face of ["N", "E", "X"]) assert.ok(!card[face].includes("<table"), `${note.type}.${face}`);
  }
});

// --------------------------------- PS5: listening / pronunciation / grammar --

test("PS5: listening, pronunciation and grammar keep their per-language translation grouping", () => {
  const note = fixtureNote({
    type: "listening",
    translations: [
      { lang: "en", text: "hurry" },
      { lang: "de", text: "eilen" },
      { lang: "en", text: "rush" },
      { lang: "de", text: "hasten" },
    ],
  });
  assert.equal(project(note).E, '<div class="center">hurry / rush<br>eilen / hasten</div>');
});

// These four were written on `word` notes before this change; word E is now
// built from senses, so they are retargeted onto the types that still use
// `translationsHtml`. The last one is the byte-identical guarantee for every
// already-minted listening/pronunciation/grammar card.
test("PS5: two values in one language share a line", () => {
  const note = fixtureNote({ type: "listening", translations: [{ lang: "en", text: "hurry" }, { lang: "en", text: "rush" }] });
  assert.equal(project(note).E, '<div class="center">hurry / rush</div>');
});

test("PS5: two languages, one value each, get a line each", () => {
  const note = fixtureNote({ type: "grammar", translations: [{ lang: "en", text: "hurry" }, { lang: "de", text: "eilen" }] });
  assert.equal(project(note).E, '<div class="center">hurry<br>eilen</div>');
});

test("PS5: language order follows first appearance", () => {
  const note = fixtureNote({
    type: "listening",
    translations: [{ lang: "de", text: "eilen" }, { lang: "en", text: "hurry" }, { lang: "de", text: "hasten" }],
  });
  assert.equal(project(note).E, '<div class="center">eilen / hasten<br>hurry</div>');
});

test("PS5: unchanged for one value per language — the already-minted cards do not move", () => {
  const note = fixtureNote({
    type: "listening",
    translations: [{ lang: "en", text: "house" }, { lang: "de", text: "Haus" }, { lang: "fr", text: "maison" }],
  });
  assert.equal(project(note).E, '<div class="center">house<br>Haus<br>maison</div>');
});

test("PS5: a translation with no language is grouped, not dropped", () => {
  const note = fixtureNote({
    type: "grammar",
    translations: [
      { lang: "en", text: "hurry" },
      { lang: "", text: "skynde" },
    ],
  });
  assert.equal(project(note).E, '<div class="center">hurry<br>skynde</div>');
});

test("PS5: the pronunciation N face is unchanged", () => {
  const note = fixtureNote({ type: "pronunciation", text: "kjøkken", transcription: "²çœkːən" });
  assert.equal(project(note).N, '<div class="center">Read out:<br><span class="lg">kjøkken</span></div>');
});

// ------------------------------------------------------- the mockup notes --
// The operator's accepted mockup notes (a fixture shared with the earlier
// `projector-senses-model` change). The old byte-identical comparison against
// that change's reference renderer was retired with the refinements: it
// described E with en/de, flex participle tables and every example, none of
// which ships any more. What survives is the structural contract.

test("every mockup note projects with E and X numbering that agree, within the example limit, no participles", () => {
  for (const note of MOCKUP_NOTES) {
    const card = project(note);
    const label = `${note.type} ${note.headword || note.text}`;
    const eNums = [...card.E.matchAll(/(?:^|<br>|<div[^>]*>)(\d+)\. /g)].map((m) => m[1]);
    const xNums = [...card.X.matchAll(/<p>(\d+)\. /g)].map((m) => m[1]);
    for (const n of xNums) assert.ok(eNums.includes(n), `${label}: X paragraph ${n} has no E line (${card.E})`);
    eNums.forEach((n, i) => assert.equal(n, String(i + 1), `${label}: E numbering contiguous`));
    for (const m of card.X.matchAll(/<p>\d+\. <i>[^<]*<\/i>(.*?)<\/p>/g)) {
      const limit = note.type === "word" && eNums.length === 1 ? 2 : 1;
      assert.ok(m[1].replace(/^<br>/, "").split("<br>").length <= limit, `${label}: more than ${limit} example(s) in a paragraph`);
    }
    assert.ok(!/pres\. part\.|perf\. part\./.test(card.X), label);
  }
});

// --------------------------------------------------- one bad note, one card --
// D-F1: a single malformed note must never fail the whole publish. These are
// the shapes a review fuzz found could still throw.

test("a null entry in senses or variants does not throw", () => {
  const note = fixtureNote({
    type: "word",
    senses: [null, { definition: { nb: ["real"] }, examples: [null, { nb: "Ekte" }] }],
    variants: [null],
  });
  const card = project(note);
  assert.equal(card.E, "<div>1. real</div>");
  assert.equal(card.X, '<div class="left"><p>1. <i></i><br>Ekte.</p></div>');
});

test("a sense whose examples all lack nb gets no dangling numbered paragraph", () => {
  const note = fixtureNote({
    type: "word",
    senses: [{ definition: { en: ["a"] }, examples: [{ en: "only a translation" }] }],
  });
  assert.equal(project(note).X, "");
});
