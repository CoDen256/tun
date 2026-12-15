import test from "node:test";
import assert from "node:assert/strict";
import { project, NOTE_TYPES } from "../src/projector.js";
import { fixtureNote } from "./fixtures/stabburNotes.js";
import { NOTES as MOCKUP_ENTRIES } from "./fixtures/mockupNotes.js";
import { projectAfter } from "./fixtures/mockupProjectorAfter.js";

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

test("PS1: a legacy tone and the surrounding slashes", () => {
  const note = fixtureNote({ type: "pronunciation", transcription: "/'kɑːlv/" });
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

test("PS3: several senses, mixed languages, a gray-italic complement", () => {
  const note = fixtureNote({
    type: "word",
    senses: [
      { definition: { en: ["lie", "tell lies"], de: ["lügen"] } },
      { definition: { en: ["lie to someone"] }, complement: "(for noen)" },
      { definition: { de: ["schwindeln"] } },
    ],
  });
  assert.equal(
    project(note).E,
    '<div class="center">1. lie / tell lies / lügen<br>2. <span class="italic darkBlue">(for noen)</span> lie to someone<br>3. schwindeln</div>',
  );
});

// The real data path is Postgres JSONB, which hands the keys back
// alphabetically whatever order they were written in — so `de` would lead
// every mixed-language line. The order is explicit for that reason.
test("PS3: definition languages render nb, en, de, then the rest, not in JSONB key order", () => {
  const note = fixtureNote({ type: "word", senses: [{ definition: { de: ["groß"], en: ["big", "large", "great"] } }] });
  assert.equal(project(note).E, '<div class="center">1. big / large / great / groß</div>');
});

test("PS3: an unknown language sorts after the known ones", () => {
  const note = fixtureNote({ type: "word", senses: [{ definition: { fr: ["grand"], de: ["groß"], nb: ["svær"] } }] });
  assert.equal(project(note).E, '<div class="center">1. svær / groß / grand</div>');
});

test("PS3: a single sense is still numbered", () => {
  const note = fixtureNote({ type: "word", senses: [{ definition: { en: ["big", "large"], de: ["groß"] } }] });
  assert.equal(project(note).E, '<div class="center">1. big / large / groß</div>');
});

test("PS3: a sense with no definition values shows an em dash so the numbering stays aligned", () => {
  const note = fixtureNote({
    type: "word",
    senses: [{ definition: {} }, { definition: { en: ["second"] } }],
  });
  assert.equal(project(note).E, '<div class="center">1. —<br>2. second</div>');
});

test("PS3: an expression adds its translations as one unnumbered trailing line", () => {
  const note = fixtureNote({
    type: "expression",
    text: "ta noe med en klype salt",
    senses: [{ definition: { en: ["not take something too literally"] } }],
    translations: [{ lang: "en", text: "take something with a pinch of salt" }],
  });
  assert.equal(
    project(note).E,
    '<div class="center">1. not take something too literally<br>take something with a pinch of salt</div>',
  );
});

test("PS3: a note with no senses has an empty E and is still a card", () => {
  const note = fixtureNote({ type: "word", senses: [] });
  const card = project(note);
  assert.equal(card.E, "");
  assert.ok(card.N.length > 0);
});

// ------------------------------------------------- PS4: word/expression X --

test("PS4: example paragraphs keep their sense numbers when a sense has none", () => {
  const note = fixtureNote({
    type: "word",
    senses: [
      { definition: { en: ["a"] }, examples: [{ nb: "Én." }] },
      { definition: { en: ["b"] }, examples: [] },
      { definition: { en: ["c"] }, examples: [{ nb: "Tre." }] },
    ],
  });
  assert.equal(project(note).X, '<div class="left"><p>1. Én.</p><p>3. Tre.</p></div>');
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

test("PS4: participles and variants become flex rows after the examples", () => {
  const note = fixtureNote({
    type: "word",
    pos: "verb",
    headword: "å lyve",
    inflections: { presens: "lyver", preteritum: "løy", perfektum: "har løyet", presens_partisipp: "lyvende", perfektum_partisipp: "løyet" },
    senses: [{ definition: { en: ["lie"] }, examples: [{ nb: "Han lyver." }] }],
    variants: [{ headword: "å lyge", inflections: { presens: "lyger", preteritum: "løy", perfektum: "har løyet" } }],
  });
  assert.equal(
    project(note).X,
    '<div class="left"><p>1. Han lyver.</p>' +
      '<p><div class="flex"><div class="width darkBlue">pres. part.</div><div class="width">lyvende</div></div>' +
      '<div class="flex"><div class="width darkBlue">perf. part.</div><div class="width">løyet</div></div></p>' +
      '<p><div class="flex"><div class="width">å lyge</div><div class="width">lyger</div><div class="width">løy</div><div class="width">har løyet</div></div></p></div>',
  );
});

test("PS4: a non-verb never gets a participle table even if the slots are stored", () => {
  const note = fixtureNote({
    type: "word",
    pos: "substantiv",
    inflections: { sg_def: "huset", presens_partisipp: "nope" },
    senses: [],
  });
  assert.ok(!project(note).X.includes("pres. part."));
});

test("PS4: an expression has no participle or variant tables", () => {
  const note = fixtureNote({
    type: "expression",
    text: "ta farvel",
    senses: [{ definition: { en: ["say goodbye"] }, examples: [{ nb: "Vi tok farvel." }] }],
    variants: [{ headword: "nope", inflections: {} }],
  });
  assert.equal(project(note).X, '<div class="left"><p>1. Vi tok farvel.</p></div>');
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
// The operator accepted `mockups/card-projections.html`, which was rendered by
// `mockups/projectorAfter.js` with its decided defaults (o1=A always numbered,
// o2=A no example translations, o3=A unsorted dropped, o4=A flex tables,
// comp=C2 gray italic). This asserts the shipped projector reproduces exactly
// what the operator signed off on, note for note.

test("every mockup note projects byte-identically to the accepted reference rendering", () => {
  for (const note of MOCKUP_NOTES) {
    const actual = project(note);
    const reference = projectAfter(note, { comp: "C2" });
    for (const face of ["N", "E", "X", "A"]) {
      assert.equal(actual[face], reference[face], `${note.type} ${note.headword || note.text} — ${face}`);
    }
    assert.deepEqual(actual.occurrences, reference.occurrences);
  }
});

// --------------------------------------------------- one bad note, one card --
// D-F1: a single malformed note must never fail the whole publish. These are
// the shapes a review fuzz found could still throw.

test("a null entry in senses or variants does not throw", () => {
  const note = fixtureNote({
    type: "word",
    senses: [null, { definition: { en: ["real"] }, examples: [null, { nb: "Ekte." }] }],
    variants: [null],
  });
  const card = project(note);
  assert.equal(card.E, '<div class="center">1. real</div>');
  assert.equal(card.X, '<div class="left"><p>1. Ekte.</p></div>');
});

test("a sense whose examples all lack nb gets no dangling numbered paragraph", () => {
  const note = fixtureNote({
    type: "word",
    senses: [{ definition: { en: ["a"] }, examples: [{ en: "only a translation" }] }],
  });
  assert.equal(project(note).X, "");
});
