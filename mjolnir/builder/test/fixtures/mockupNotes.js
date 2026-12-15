// COPIED VERBATIM from `openspec/changes/projector-senses-model/mockups/notes.js`,
// the operator-accepted reference for that change (2026-12-15). It lives here
// because `projector.test.js` asserts the shipped projector still reproduces it
// byte for byte, and the change folder moves under `archive/` once archived.
// Sample notes in stabbur's NEW GET /api/notes shape.
const ex = (nb, en, de) => ({ nb, ...(en ? { en } : {}), ...(de ? { de } : {}) });

export const NOTES = [
  {
    slug: "01-lyve",
    show: [{ label: "AFTER · C1", opts: {} }, { label: "AFTER · C2", opts: { comp: "C2" } }],
    note: {
      type: "word", text: "lyve", headword: "å lyve", pos: "verb", transcription: "²lyːvə",
      inflections: { infinitiv: "å lyve", presens: "lyver", preteritum: "løy", perfektum: "har løyet", presens_partisipp: "lyvende", perfektum_partisipp: "løyet" },
      variants: [
        { headword: "å lyge", inflections: { infinitiv: "å lyge", presens: "lyger", preteritum: "løy", perfektum: "har løyet" } },
        { headword: "å ljuge", inflections: { infinitiv: "å ljuge", presens: "ljuger", preteritum: "laug/løy", perfektum: "har loge/har løyet" } },
        { headword: "å juge", inflections: { infinitiv: "å juge", presens: "juger", preteritum: "jug/løy", perfektum: "har juget" } },
      ],
      senses: [
        { definition: { en: ["lie", "tell lies"], de: ["lügen"] }, examples: [ex("Han lyver om alderen sin.", "He lies about his age."), ex("Det er ikke pent å lyve.", "It isn't nice to lie.")] },
        { definition: { en: ["lie to someone"] }, complement: "(for noen)", examples: [ex("Du lyver for meg!", "You are lying to me!")] },
        { definition: { de: ["schwindeln"] }, examples: [] },
      ],
      unsorted_examples: [], translations: [], audio_blob: "b1", grammar_rule_id: null,
    },
  },
  {
    slug: "02-tank",
    show: null,
    note: {
      type: "word", text: "tank", headword: "en tank", pos: "substantiv", transcription: "¹taŋk",
      inflections: { article: "en", sg_indef: "tank", sg_def: "tanken", pl_indef: "tanker", pl_def: "tankene" },
      variants: [],
      senses: [
        { definition: { en: ["tank", "container"], de: ["Tank", "Behälter"] }, examples: [ex("Tanken er full av vann.", "The tank is full of water."), ex("Vi fylte tanken med bensin.", "We filled the tank with petrol.")] },
        { definition: { en: ["tank"], de: ["Panzer"] }, examples: [ex("Tankene rullet inn i byen.", "The tanks rolled into the city.", "Die Panzer rollten in die Stadt.")] },
      ],
      unsorted_examples: [ex("Han kjøpte en ny tank til akvariet.", "He bought a new tank for the aquarium.")],
      translations: [], audio_blob: "b2", grammar_rule_id: null,
    },
  },
  {
    slug: "03-stor",
    show: null,
    note: {
      type: "word", text: "stor", headword: "stor", pos: "adjektiv", transcription: "¹stuːr",
      inflections: { positiv: "stor", nøytrum: "stort", flertall: "store", komparativ: "større", superlativ: "størst" },
      variants: [],
      senses: [{ definition: { en: ["big", "large", "great"], de: ["groß"] }, examples: [ex("Huset er stort.", "The house is big.")] }],
      unsorted_examples: [], translations: [], audio_blob: "b3", grammar_rule_id: null,
    },
  },
  {
    slug: "04-ta-farvel",
    show: [{ label: "AFTER · C1", opts: {} }, { label: "AFTER · C2", opts: { comp: "C2" } }],
    note: {
      type: "word", text: "ta farvel", headword: "å ta farvel", pos: "verb", transcription: null,
      inflections: {}, variants: [],
      senses: [{ definition: { de: ["sich verabschieden"] }, complement: "(med noen/noe)", examples: [] }],
      unsorted_examples: [], translations: [], audio_blob: null, grammar_rule_id: null,
    },
  },
  {
    slug: "05-fort",
    note: {
      type: "word", text: "fort", headword: "fort", pos: "adverb", transcription: "¹fʊʈ",
      inflections: { form: "fort", komparativ: "fortere", superlativ: "fortest" }, variants: [],
      senses: [
        { definition: { en: ["fast", "quickly"], de: ["schnell"] }, examples: [ex("Hun løper fort.", "She runs fast.")] },
        { definition: { en: ["soon", "easily"], de: ["leicht", "schnell"] }, examples: [ex("Det kan fort bli dyrt.", "That can easily get expensive.")] },
      ],
      unsorted_examples: [], translations: [], audio_blob: "b5", grammar_rule_id: null,
    },
  },
  {
    slug: "06-paa",
    note: {
      type: "word", text: "på", headword: "på", pos: "preposisjon", transcription: "¹poː",
      inflections: {}, variants: [],
      senses: [
        { definition: { en: ["on, upon (position on top of a surface)"], de: ["auf"] }, examples: [ex("Boka ligger på bordet."), ex("Det står et navn på døra."), ex("Hun satt på en benk i parken.")] },
        { definition: { en: ["at, in (about a place, an institution or an event)"], de: ["in", "auf", "bei"] }, examples: [ex("Han jobber på sykehuset."), ex("Vi møttes på en fest."), ex("Barna er på skolen.")] },
        { definition: { en: ["in, on (about time: days, seasons, periods)"], de: ["am", "im", "an"] }, examples: [ex("Vi drar på mandag."), ex("Det er kaldt her på vinteren.")] },
        { definition: { en: ["in (about a language or a manner)"], de: ["auf"] }, examples: [ex("Si det på norsk!"), ex("Hun gjorde det på sin egen måte.")] },
        { definition: { en: ["of (about parts, belonging or an amount)"], de: ["von"] }, examples: [ex("taket på huset"), ex("en bil på to tonn")] },
        { definition: { en: ["at, to (about the direction of attention or gaze)"], de: ["auf", "an"] }, examples: [ex("Se på meg!"), ex("Hun tenker på deg hele tiden."), ex("Jeg venter på bussen.")] },
      ],
      unsorted_examples: [], translations: [], audio_blob: "b6", grammar_rule_id: null,
    },
  },
  {
    slug: "07-skaare",
    note: {
      type: "word", text: "skåre", headword: "en skåre", pos: "substantiv", transcription: "²skoːrə",
      inflections: { article: "en", sg_indef: "skåre", sg_def: "skåren", pl_indef: "skårer", pl_def: "skårene" },
      variants: [{ headword: "en score", inflections: { article: "en", sg_indef: "score", sg_def: "scoren", pl_indef: "scorer", pl_def: "scorene" } }],
      senses: [{ definition: { en: ["score"], de: ["Punktzahl", "Spielstand"] }, examples: [ex("Skåren var 2–1 ved pause.", "The score was 2–1 at half-time.")] }],
      unsorted_examples: [], translations: [], audio_blob: "b7", grammar_rule_id: null,
    },
  },
  {
    slug: "08-klype-salt",
    note: {
      type: "expression", text: "ta noe med en klype salt", headword: "", pos: null, transcription: null,
      inflections: {}, variants: [],
      senses: [
        { definition: { en: ["not take something too literally"], de: ["etwas nicht für bare Münze nehmen"] }, examples: [ex("Du må ta det han sier med en klype salt.", "You have to take what he says with a pinch of salt."), ex("Slike tall bør tas med en klype salt.", "Figures like that should be taken with a grain of salt.")] },
        { definition: { en: ["be sceptical about something"] }, examples: [] },
      ],
      unsorted_examples: [], translations: [{ lang: "en", text: "take something with a pinch of salt" }], audio_blob: "b8", grammar_rule_id: null,
    },
  },
  {
    slug: "09-regner",
    note: {
      type: "listening", text: "Det regner i dag.", headword: "", pos: null, transcription: "[deː ²ræɪnər iː ¹dɑːɡ]",
      inflections: {}, variants: [], senses: [], unsorted_examples: [],
      translations: [{ lang: "en", text: "It is raining today." }], audio_blob: "b9", grammar_rule_id: null,
    },
  },
  {
    slug: "10-kjoekken",
    note: {
      type: "pronunciation", text: "kjøkken", headword: "", pos: null, transcription: "/²çœkːən/",
      inflections: {}, variants: [], senses: [], unsorted_examples: [], translations: [], audio_blob: "b10", grammar_rule_id: null,
    },
  },
];

// NEW shape -> the OLD shape the current projector reads.
export function toOldShape(n) {
  const tr = (n.transcription || "").replace(/^[\/\[\]]+|[\/\[\]]+$/g, "").replace(/¹/g, "'").replace(/²/g, '"');
  const translations = [];
  for (const s of n.senses || []) for (const [lang, vals] of Object.entries(s.definition || {})) for (const text of vals) translations.push({ lang, text });
  translations.push(...(n.translations || []));
  return {
    type: n.type,
    text: (n.headword && n.headword.trim()) || n.text,
    pos: n.pos,
    inflections: n.inflections,
    transcription: tr ? `/${tr}/` : null,
    translations,
    examples: (n.senses || []).flatMap((s) => (s.examples || []).map((e) => e.nb)),
    audio_blob: n.audio_blob,
    grammar_rule_id: n.grammar_rule_id,
  };
}
