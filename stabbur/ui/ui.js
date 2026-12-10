// ui.js — stabbur's operator console (vanilla JS, no framework, no build
// step — D46).
//
// stabbur-editor-redesign: ONE editor serves the triage belt, a note opened
// from the Notes list, and New note (design D1). Its look and interaction are
// the locked reference, openspec/changes/stabbur-editor-redesign/mockups/
// stabbur-editor-redesign.html (D2), and this file is deliberately shaped like
// that mockup: the whole app is rendered from state into #app, every click
// re-renders, and typing only updates values, done-markers and the Save state.
//
// State lives in five objects:
//   S — shell: page, layout, open sheet/menu/popover, cached settings
//   E — the editor session for the note on screen (null when none)
//   T — the triage belt: queues, the in-memory queue, the undo history
//   N — the Notes list: filters, sort, page, rows
//   G — the grammar pages
//
// Hash routes: #/triage, #/notes, #/notes/:id, #/new-note, #/dups,
// #/grammar, #/grammar/:id, #/grammar/new, #/settings.

'use strict';

(() => {
  // Empty at the domain root (local dev); the mount prefix (e.g. "/stabbur")
  // behind the gateway — substituted into index.html by app.py from the
  // proxy's X-Forwarded-Prefix header.
  const API_BASE = window.STABBUR_PREFIX || '';
  const app = document.getElementById('app');

  /* ------------------------------------------------------------- icons -- */
  const P = {
    spark: '<path d="M12 3.5l1.6 4.9 4.9 1.6-4.9 1.6L12 16.5l-1.6-4.9L5.5 10l4.9-1.6z"/><path d="M18.5 15.5l.6 1.9 1.9.6-1.9.6-.6 1.9-.6-1.9-1.9-.6 1.9-.6z"/>',
    trash: '<path d="M4.5 7h15M9.5 7V4.8h5V7M6.5 7l.8 12.2h9.4L17.5 7"/>',
    skip: '<path d="M6 6l6 6-6 6M13 6l6 6-6 6"/>',
    prev: '<path d="M9 14.5L4.5 10 9 5.5"/><path d="M4.5 10h10a5 5 0 010 10H12"/>',
    more: '<circle cx="5.5" cy="12" r="1.1"/><circle cx="12" cy="12" r="1.1"/><circle cx="18.5" cy="12" r="1.1"/>',
    play: '<path d="M8 5.5v13l10.5-6.5z"/>',
    pause: '<path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>',
    rerun: '<path d="M19.5 12a7.5 7.5 0 11-2.2-5.3"/><path d="M19.5 4.5v4h-4"/>',
    back: '<path d="M14.5 5.5L8 12l6.5 6.5"/>',
    dup: '<rect x="8.5" y="8.5" width="11" height="11" rx="1.5"/><path d="M15.5 8.5V5.5a1 1 0 00-1-1h-9a1 1 0 00-1 1v9a1 1 0 001 1h3"/>',
    up: '<path d="M12 15.5V4.5M7.5 9L12 4.5 16.5 9"/><path d="M4.5 15v4.5h15V15"/>',
    clip: '<rect x="6" y="5" width="12" height="15.5" rx="1.5"/><path d="M9.5 5V3.5h5V5"/><path d="M9 11h6M9 14.5h4"/>',
    ext: '<path d="M10 5H5.5v13.5H19V14"/><path d="M13.5 4.5h6v6M19.5 4.5l-8 8"/>',
    drag: '<circle cx="9" cy="7" r=".9"/><circle cx="15" cy="7" r=".9"/><circle cx="9" cy="12" r=".9"/><circle cx="15" cy="12" r=".9"/><circle cx="9" cy="17" r=".9"/><circle cx="15" cy="17" r=".9"/>',
    search: '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.6-4.6"/>',
    filter: '<path d="M4 6.5h16M7 12h10M10 17.5h4"/>',
    snd: '<path d="M4.5 9.5h3l4.5-4v13l-4.5-4h-3z"/><path d="M15.5 9a4 4 0 010 6M18 6.5a7.5 7.5 0 010 11"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    merge: '<path d="M6 4.5v4.5a4 4 0 004 4h8"/><path d="M14.5 9.5L18 13l-3.5 3.5"/><path d="M6 19.5v-6"/>',
    caret: '<path d="M7 10l5 5 5-5"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    pen: '<path d="M15 5l4 4L8.5 19.5H4.5v-4z"/>',
    sort: '<path d="M8 5v14M4.5 15.5L8 19l3.5-3.5M16 19V5M12.5 8.5L16 5l3.5 3.5"/>',
    warn: '<path d="M12 4.2L3.2 19.3h17.6z"/><path d="M12 10v4.3M12 16.8v.2"/>',
    info: '<circle cx="12" cy="12" r="8"/><path d="M12 11v5M12 8v.2"/>',
    phone: '<rect x="7" y="3.5" width="10" height="17" rx="2"/><path d="M11 17.5h2"/>',
    clock: '<circle cx="12" cy="12" r="7.5"/><path d="M12 8v4.5l3 1.8"/>',
    upa: '<path d="M12 19V5M6.5 10.5L12 5l5.5 5.5"/>',
    dna: '<path d="M12 5v14M6.5 13.5L12 19l5.5-5.5"/>',
    split: '<path d="M6 4.5v5a3 3 0 003 3h6a3 3 0 013 3v4"/><path d="M15.5 17l2.5 2.5 2.5-2.5"/><path d="M6 12.5v7"/>',
    tray: '<path d="M4.5 13.5l2-8h11l2 8v5h-15z"/><path d="M4.5 13.5h4.5a3 3 0 006 0h4.5"/>',
  };
  const ic = (n, c = '') => `<svg class="i ${c}" viewBox="0 0 24 24" aria-hidden="true">${P[n]}</svg>`;
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /* ------------------------------------------------------------ domain -- */
  const TYPES = ['word', 'expression', 'listening', 'pronunciation', 'grammar'];
  // stabbur-senses-model SM17: smia's thirteen values (smia/pos.py), in
  // smia's order. Only substantiv, verb, adjektiv and adverb have slots.
  const POS = ['substantiv', 'verb', 'adjektiv', 'adverb', 'preposisjon', 'konjunksjon', 'subjunksjon', 'pronomen', 'determinativ', 'interjeksjon', 'egennavn', 'tallord', 'uttrykk'];
  const POSAB = { substantiv: 'subst', adjektiv: 'adj', verb: 'verb', adverb: 'adv', preposisjon: 'prep', konjunksjon: 'konj', subjunksjon: 'sbu', pronomen: 'pron', determinativ: 'det', interjeksjon: 'interj', egennavn: 'egen', tallord: 'tall', uttrykk: 'uttr' };

  // stabbur-senses-model SM5: the fields each note type USES — the same
  // table as db/models.py NOTE_TYPE_FIELDS. The editor shows only these. A
  // type change HIDES the others and never deletes them (SM7): the form
  // keeps every value and a save sends every value, so changing the type
  // back shows them again.
  const TYPE_FIELDS = {
    word: ['headword', 'pos', 'inflections', 'transcription', 'audio', 'senses', 'unsorted_examples'],
    expression: ['transcription', 'audio', 'senses', 'unsorted_examples', 'translations'],
    listening: ['transcription', 'audio', 'translations'],
    pronunciation: ['transcription', 'audio', 'translations'],
    grammar: ['audio', 'translations', 'grammar_rule_id'],
  };
  // A note's one-line gloss for lists and banners: its type's own meaning
  // field — the first sense's first non-nb (else nb) line on a word or
  // expression note, the first machine translation otherwise.
  function glossOf(n) {
    if (!n) return '';
    const fields = TYPE_FIELDS[n.type] || TYPE_FIELDS.word;
    const sense = fields.includes('senses') && (n.senses || [])[0];
    if (sense) {
      const d = sense.definition || {};
      const k = Object.keys(d).find((l) => l !== 'nb') || 'nb';
      if (d[k]) return d[k];
    }
    if (fields.includes('translations') && n.translations && n.translations[0]) return n.translations[0].text;
    return '';
  }
  const typeHas = (field, type) => (TYPE_FIELDS[type || (E && E.f.type)] || TYPE_FIELDS.word).includes(field);
  // Which note field a lookup kind fills — a kind whose field the type
  // lacks is neither prefilled nor offered (SM-E04: no translations
  // request on a word note).
  const KIND_FIELD = { pos: 'pos', inflections: 'inflections', ipa: 'transcription', translations: 'translations', audio: 'audio', stt: 'text', definitions: 'senses', expressions: 'senses' };
  const kindApplies = (kind) => kind === 'stt' || typeHas(KIND_FIELD[kind] || kind);

  // The stored inflection keys per part of speech, with the label the editor
  // shows for each. The keys are the data model's (unchanged); the labels are
  // the mockup's. `article` is the noun's own field (the indefinite form is
  // stored without it), shown first so the row reads "en | bil".
  const SHAPES = {
    substantiv: [['article', 'artikkel'], ['sg_indef', 'ubestemt entall'], ['sg_def', 'bestemt entall'], ['pl_indef', 'ubestemt flertall'], ['pl_def', 'bestemt flertall']],
    adjektiv: [['positiv', 'hankjønn / hunkjønn'], ['nøytrum', 'intetkjønn'], ['flertall', 'flertall / bestemt'], ['komparativ', 'komparativ'], ['superlativ', 'superlativ']],
    // SM17: the four participle slots, in smia's canonical slot order.
    verb: [['infinitiv', 'infinitiv'], ['presens', 'presens'], ['preteritum', 'preteritum'], ['perfektum', 'perfektum'], ['presens_partisipp', 'presens partisipp'], ['perfektum_partisipp', 'perfektum partisipp'], ['perfektum_partisipp_nøytrum', 'perfektum partisipp intetkjønn'], ['perfektum_partisipp_flertall', 'perfektum partisipp flertall']],
    adverb: [['form', 'form'], ['komparativ', 'komparativ'], ['superlativ', 'superlativ']],
  };
  // Inflections count toward the done-markers only for these — the same
  // three routes/notes.py's completeness (and so the list's Complete column
  // and its least-complete sort) counts, so the marker and the column agree.
  const PARADIGM_POS = ['substantiv', 'adjektiv', 'verb'];
  const shapeKeys = (pos) => (SHAPES[pos] || []).map(([k]) => k);
  const shapeLabel = (key) => {
    for (const shape of Object.values(SHAPES)) for (const [k, l] of shape) if (k === key) return l;
    return key.replace(/_/g, ' ');
  };

  // stabbur-senses-model task 3.7: `examples` is gone (smia removed /examples).
  const KINDS = { pos: 'Part of speech', ipa: 'Pronunciation', translations: 'Translations', inflections: 'Inflections', audio: 'Audio', stt: 'Text from audio', definitions: 'Senses' };
  // Which smia endpoint (and which Settings provider list) a sheet reads.
  // Part of speech has no endpoint of its own: it reads the inflections
  // lookup's reported `pos` (smia-enrichment-panel design D5).
  const API_KIND = { pos: 'inflections', inflections: 'inflections', ipa: 'ipa', translations: 'translations', audio: 'tts', definitions: 'definitions' };
  // forvo/filmot have no API, so they are links at the bottom of the audio
  // sheet, never boxes (design D9). Since tts-afterfixes they come from
  // smia's own `/links` kind (one call, no provider), ordered and switched
  // by the `links` provider list — never from /tts (SM30).
  const LINKP = ['forvo', 'filmot'];
  // Settings lists, in the reference's order. `pos` is its own list (served
  // from the inflections lookup, ordered independently); `stt` is smia's.
  // The Settings lists, in the reference's order, with the translations
  // entry expanded to one list per target language (design D4) — the
  // generic translations list is not shown, it is only the seed a new
  // language's list resolves from.
  const settingsKinds = () => [
    ['pos', 'Part of speech'],
    ['ipa', 'Pronunciation'],
    ...targetLangs().map((lang) => [trKey(lang), `Translations · ${lang}`]),
    ['inflections', 'Inflections'],
    ['expressions', 'Expressions'],
    ['tts', 'Audio'],
    ['links', 'Audio links'],
    ['stt', 'Text from audio'],
  ];
  // Which Settings provider list a sheet follows (the endpoint is API_KIND).
  const PREF_KIND = { pos: 'pos', inflections: 'inflections', ipa: 'ipa', translations: 'translations', audio: 'tts', stt: 'stt', definitions: 'definitions' };
  const LANG_FALLBACK = ['en', 'de', 'fr', 'sv', 'es'];
  // stabbur-duplicates: Duplicates sits between Notes and Grammar.
  const NAV = [['triage', 'Triage'], ['notes', 'Notes'], ['dups', 'Duplicates'], ['grammar', 'Grammar'], ['settings', 'Settings']];

  // design D9, the one slash rule, shared by the candidate normaliser here
  // and by the migration that split the stored rows: a translation value is
  // split on EVERY "/", spaces or no spaces; each part is trimmed; an empty
  // part is dropped; a value that yields no part is kept as it was.
  function splitAlternatives(text) {
    const raw = String(text == null ? '' : text);
    if (!raw.includes('/')) return [raw];
    const parts = raw.split('/').map((x) => x.trim()).filter(Boolean);
    return parts.length ? parts : [raw];
  }

  // smia's `_pos_for()` fallback tokens, mapped onto the canonical six.
  const POS_FALLBACK_MAP = { prep: 'preposisjon', konj: 'konjunksjon', sbu: 'konjunksjon', subst: 'substantiv' };
  function canonicalPos(raw) {
    if (!raw) return null;
    return POS.includes(raw) ? raw : (POS_FALLBACK_MAP[raw] || null);
  }

  // stabbur-triage-queues D5: part of speech ORDERS candidates, it never
  // filters them. Only a LEADING BRACKETED tag counts ("[verb] å komme i
  // vei"); dictcc_static's unbracketed "noun Br." is deliberately untagged.
  // Tags are normalised on both sides — dict.cc is English, stabbur Norwegian.
  const POS_TAG_ALIASES = {
    noun: 'substantiv', substantiv: 'substantiv', verb: 'verb', adj: 'adjektiv', adjective: 'adjektiv', adjektiv: 'adjektiv',
    adv: 'adverb', adverb: 'adverb', prep: 'preposisjon', preposisjon: 'preposisjon', conj: 'konjunksjon', konjunksjon: 'konjunksjon',
  };
  function normalizePosTag(raw) {
    if (!raw) return null;
    const key = String(raw).trim().toLowerCase().replace(/\.$/, '');
    return POS_TAG_ALIASES[key] || key || null;
  }
  function contextPosTag(context) {
    const m = context ? /^\s*\[([^\]]+)\]/.exec(context) : null;
    return m ? normalizePosTag(m[1]) : null;
  }
  // A stable partition: candidates matching the note's part of speech first.
  // With no part of speech, or no match, the provider's order is untouched.
  function orderByPos(list, notePos) {
    const wanted = normalizePosTag(notePos);
    if (!wanted) return list.slice();
    const match = list.filter((c) => c.tag === wanted);
    if (!match.length) return list.slice();
    return match.concat(list.filter((c) => c.tag !== wanted));
  }

  // Norwegian paradigm forms carry their grammatical marker in running text
  // (å ringe, har ringt, en ring); once filed under their own labelled field
  // the marker is stripped. A superlativ "strengest/strengeste" keeps the
  // first form.
  const INFL_PREFIX_STOPWORDS = { infinitiv: ['å'], perfektum: ['har', 'er'], sg_indef: ['en', 'et', 'ei'], sg_def: ['en', 'et', 'ei'] };
  // stabbur-senses-model SM17 retires that stripping: slot values are stored
  // AS SMIA SENDS THEM (`å kaste`, `har kastet`, `kastet/kasta`). The
  // function stays as the one seam every slot value passes through.
  function normalizeInflectionValue(field, value) {
    return value;
  }
  // The article cut off sg_indef/sg_def is the noun's own `article` field.
  function deriveArticleToken(paradigm) {
    const source = paradigm && (paradigm.sg_indef || paradigm.sg_def);
    if (typeof source !== 'string') return null;
    const tokens = source.trim().split(/\s+/);
    return tokens.length > 1 && INFL_PREFIX_STOPWORDS.sg_indef.includes(tokens[0].toLowerCase()) ? tokens[0].toLowerCase() : null;
  }

  // Lemma follows a guess derived from the text until it is edited directly:
  // a leading article / infinitive marker and a trailing particle are
  // stripped ("å legge til" -> "legge").
  const LEMMA_PREFIX_STOPWORDS = new Set(['en', 'ei', 'et', 'å']);
  const LEMMA_SUFFIX_STOPWORDS = new Set(['til', 'ut', 'inn', 'opp', 'ned', 'av', 'på', 'i', 'om', 'for', 'fra', 'med', 'etter', 'over', 'under', 'sammen']);
  function deriveLemmaGuess(text) {
    const tokens = (text || '').trim().split(/\s+/).filter(Boolean);
    if (tokens.length <= 1) return tokens[0] || '';
    let start = 0;
    let end = tokens.length - 1;
    while (start < end && LEMMA_PREFIX_STOPWORDS.has(tokens[start].toLowerCase())) start += 1;
    while (end > start && LEMMA_SUFFIX_STOPWORDS.has(tokens[end].toLowerCase())) end -= 1;
    return tokens.slice(start, end + 1).join(' ');
  }
  // Examples and audio search the whole phrase, only a leading article or
  // infinitive marker stripped.
  function deriveExamplesQuery(text) {
    const tokens = (text || '').trim().split(/\s+/).filter(Boolean);
    if (tokens.length <= 1) return tokens[0] || '';
    let start = 0;
    while (start < tokens.length - 1 && LEMMA_PREFIX_STOPWORDS.has(tokens[start].toLowerCase())) start += 1;
    return tokens.slice(start).join(' ');
  }

  // stabbur stores the macro-language "no"; smia's providers want "nb".
  const smiaLang = (sourceLang) => (sourceLang === 'no' ? 'nb' : (sourceLang || 'nb'));

  // The gap marker for a token smia resolved nothing for — an assembled
  // transcription with a hole in it must LOOK like one.
  const TRANSCRIPTION_GAP = '…';

  /* --------------------------------------------------------------- api -- */
  async function api(path, options = {}) {
    let resp;
    try {
      // `no-store`: these are the operator's own mutable state, never
      // cacheable. Observed 2026-11-23 — after a settings change and a
      // reload the boot `loadSettings()` came back with the PREVIOUS
      // sheet count from Chrome's cache, so the page asked providers for a
      // number the operator had already changed. None of these responses
      // carries a Cache-Control header, which leaves it to the browser's
      // heuristics.
      resp = await fetch(`${API_BASE}${path}`, { cache: 'no-store', ...options });
    } catch (err) {
      return { status: 0, body: { error: `network error: ${err.message}` } };
    }
    const text = await resp.text();
    let body;
    try { body = JSON.parse(text); } catch { body = text; }
    return { status: resp.status, body };
  }
  const jsonReq = (method, body) => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const errMsg = (r, fallback = 'Something went wrong') => (r && r.body && r.body.error) || (r && r.status ? `${fallback} (${r.status})` : fallback);
  function qs(params) {
    const usp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v !== null && v !== undefined && v !== '') usp.set(k, v); });
    const s = usp.toString();
    return s ? `?${s}` : '';
  }
  const blobUrl = (sha) => `${API_BASE}/blob/${sha}`;
  const previewUrl = (sha) => `${API_BASE}/api/enrich/tts/preview/${sha}`;

  /* ------------------------------------------------------------- state -- */
  const mq = window.matchMedia('(min-width: 960px)');
  const S = {
    page: 'notes', id: null, vp: mq.matches ? 'desktop' : 'phone',
    settings: null, catalog: null, rules: null,
    tab: 'word', sheet: null, menu: null, confirm: null, pick: null,
    playKey: null, clipBusy: false, clipLog: '',
    dpop: false, // the identical-notes popover (desktop) / sheet (phone) is open
    copyOf: {}, // note id -> the text of the note it was duplicated from (this session)
  };
  let E = null;
  const T = {
    queues: [], selectedId: null, adhoc: null, counts: {},
    queue: [], index: 0, history: [], loading: false, truncated: false, busy: false,
  };
  const N = {
    F: blankFilters(), sort: 'updated', q: '', limit: 50, offset: 0,
    rows: [], total: 0, all: null, loading: false, seq: 0, error: null,
  };
  const G = { list: null, rule: null, used: [], edit: false, title: '', html: '', isNew: false, loading: false };
  // stabbur-duplicates: the Duplicates page.
  const D = { groups: null, groupCount: 0, readyCount: 0, error: null, seq: 0 };

  function blankFilters() { return { status: 'any', type: [], pos: [], origin: [], audio: 'any', missing: [], within: 'any' }; }

  /* -------------------------------------------------- settings + look -- */
  const DEFAULT_SETTINGS = {
    default_target_langs: ['en', 'de'], providers: {}, triage_navigate_save: 'autosave',
    override_prefill: true, theme: 'auto', value_color: 'blue', value_color_custom: null,
    youtube_clip_before_sec: 5, youtube_clip_after_sec: 5,
    // stabbur-senses-model: the Settings sections (settings_store.py
    // SECTION_DEFAULTS), used only until the first settings read lands.
    prefill: { on_open: { triage: true, editor: false }, inflection_gate: true, auto_continue: { triage: 0, editor: 0 }, stages: { definitions: 2, ipa: 2, audio: 2, expressions: 2 } },
    definitions: { languages: {}, grouping: 'provider', prefill_senses: 3, prefill_examples: 2 },
    ipa: { dialects: { order: ['standard', 'east', 'southwest', 'west', 'central', 'north'], disabled: [] } },
    audio: { dialects: { order: ['standard', 'east', 'southwest', 'west', 'central', 'north', 'unassigned'], disabled: [] } },
    expressions: { grouping: 'provider' },
  };
  const settings = () => S.settings || DEFAULT_SETTINGS;

  // Theme + value colour (D12). The same three attributes index.html's
  // inline script sets before first paint; cached for that script's
  // fallback when the server cannot read them.
  function applyLook(s) {
    const r = document.documentElement;
    if (s.theme === 'light' || s.theme === 'dark') r.dataset.theme = s.theme; else delete r.dataset.theme;
    r.dataset.val = s.value_color || 'blue';
    if (s.value_color === 'custom' && s.value_color_custom) r.style.setProperty('--val', s.value_color_custom);
    else r.style.removeProperty('--val');
    try {
      localStorage.setItem('stabbur_look', JSON.stringify({ theme: s.theme, value_color: s.value_color, value_color_custom: s.value_color_custom }));
    } catch { /* private mode */ }
  }
  async function loadSettings() {
    const r = await api('/api/settings');
    if (r.status === 200) { S.settings = r.body; applyLook(r.body); }
    return settings();
  }
  // Settings saves are OPTIMISTIC and LOCAL-FIRST (design D4). The page is
  // the truth the moment the operator acts; a save only reports back.
  //
  // Three things follow, and each of them is the fix for something that was
  // observed going wrong:
  //
  //  * the change is applied to `S.settings` BEFORE the request goes out, so
  //    nothing on screen waits for a round trip;
  //  * a reply never re-renders the page unless it is the newest save AND
  //    nothing else is in flight — the old code re-rendered from the
  //    server's body on every reply, which undid a second drag made while
  //    the first was saving and destroyed the DOM of a drag still in
  //    progress;
  //  * state is reported INLINE per section or list ("Saving…" -> "✓ Saved",
  //    or the error), never as a toast per save.
  //
  // On failure the stored value is read back, so the list returns to what is
  // actually saved rather than keeping a change that did not take.
  const SAVE = { seq: 0, inflight: 0, per: {}, st: {} };
  function setSaveStatus(key, text, cls) {
    SAVE.st[key] = text ? { text, cls } : null;
    app.querySelectorAll(`[data-st="${CSS.escape(key)}"]`).forEach((el) => {
      el.textContent = text || '';
      el.className = `savest ${cls || ''}`;
    });
  }
  function saveStatusSpan(key) {
    const v = SAVE.st[key];
    return `<span class="savest ${v ? v.cls : ''}" data-st="${esc(key)}" aria-live="polite">${v ? esc(v.text) : ''}</span>`;
  }
  const savingLabel = (n) => (n > 1 ? `Saving… (${n})` : 'Saving…');
  // `apply()` mutates S.settings; `updates` is the PATCH body. `key` names
  // the section or list whose status line reports this save.
  async function saveSettings(key, apply, updates) {
    apply();
    applyLook(settings());
    // The optimistic change has to reach the SCREEN, not just S.settings —
    // a stepper or a segmented control has no other way to show it. Never
    // while a drag is in progress, though: `render()` replaces app.innerHTML
    // and would leave the drag mutating a detached list.
    if (!DRAG) render();
    const mine = (SAVE.seq += 1);
    SAVE.per[key] = (SAVE.per[key] || 0) + 1;
    SAVE.inflight += 1;
    setSaveStatus(key, savingLabel(SAVE.per[key]), '');
    const r = await api('/api/settings', jsonReq('PATCH', updates));
    SAVE.inflight -= 1;
    SAVE.per[key] = Math.max(0, (SAVE.per[key] || 1) - 1);
    if (r.status !== 200) {
      setSaveStatus(key, errMsg(r, 'Could not save'), 'bad');
      await loadSettings();
      render();
      return false;
    }
    // The server's reconciled body is adopted only when this is still the
    // newest save and none is in flight — otherwise it would be an older
    // picture of state the operator has already changed.
    // …and never while a drag is in progress: re-rendering under the
    // operator's finger is exactly what S02 forbids. The local state is
    // already right; only the server's reconciliation is skipped, and the
    // next settings read brings that back.
    if (mine === SAVE.seq && SAVE.inflight === 0 && !DRAG) { S.settings = r.body; applyLook(r.body); render(); }
    if (SAVE.per[key] > 0) { setSaveStatus(key, savingLabel(SAVE.per[key]), ''); return true; }
    setSaveStatus(key, '✓ Saved', 'ok');
    setTimeout(() => {
      if (!SAVE.per[key] && SAVE.st[key] && SAVE.st[key].cls === 'ok') setSaveStatus(key, '', '');
    }, 2200);
    return true;
  }
  // Which status line a scalar preference reports on. Mirrors the sections
  // of the Settings page; a key with no entry reports on "exs".
  const SETTING_SECTION = {
    theme: 'appearance', value_color: 'appearance', value_color_custom: 'appearance',
    prefill: 'prefill', definitions: 'definitions', triage_navigate_save: 'triage',
    override_prefill: 'lookups', default_target_langs: 'lookups',
    youtube_clip_before_sec: 'lookups', youtube_clip_after_sec: 'lookups',
  };
  function patchSettings(updates) {
    const key = SETTING_SECTION[Object.keys(updates)[0]] || 'lookups';
    return saveSettings(key, () => { S.settings = { ...settings(), ...updates }; }, updates);
  }
  // stabbur-senses-model: a Settings SECTION (prefill, definitions, ipa,
  // audio, expressions) is one object, and a PATCH carries any part of it —
  // the server deep-merges. Locally it is deep-merged the same way, so a
  // partial change never drops the section's other keys.
  const deepMerge = (a, b) => {
    const out = { ...(a || {}) };
    Object.entries(b || {}).forEach(([k, v]) => {
      out[k] = v && typeof v === 'object' && !Array.isArray(v) && out[k] && typeof out[k] === 'object' && !Array.isArray(out[k]) ? deepMerge(out[k], v) : v;
    });
    return out;
  };
  function patchSection(section, fragment, statusKey) {
    return saveSettings(statusKey || SETTING_SECTION[section] || section, () => {
      S.settings = { ...settings(), [section]: deepMerge(settings()[section], fragment) };
    }, { [section]: fragment });
  }
  async function loadCatalog() {
    if (S.catalog) return S.catalog;
    const r = await api('/api/enrich/providers');
    if (r.status === 200) S.catalog = r.body;
    return S.catalog || {};
  }
  async function loadRules(force) {
    if (S.rules && !force) return S.rules;
    const r = await api('/api/grammar_rules?sort=title_asc');
    S.rules = r.status === 200 ? r.body : (S.rules || []);
    return S.rules;
  }
  const ruleById = (id) => (S.rules || []).find((r) => r.id === id) || null;

  // Grammar HTML is operator content behind auth, but it is rendered, so
  // scripts and handlers must not run (design D13): drop executable and
  // embedding elements, every on* attribute, and javascript:/data: URLs.
  // SVG's SMIL elements (animate, set, …) can rewrite an href to a
  // javascript: URL, so they go too (both spellings: SVG names are
  // case-sensitive to selectors).
  const UNSAFE_TAGS = 'script,style,iframe,frame,frameset,object,embed,link,meta,base,form,noscript,template,'
    + 'animate,animateMotion,animatemotion,animateTransform,animatetransform,set,handler,listener';
  function sanitizeHtml(html) {
    const doc = new DOMParser().parseFromString(`<body>${html || ''}</body>`, 'text/html');
    doc.body.querySelectorAll(UNSAFE_TAGS).forEach((el) => el.remove());
    doc.body.querySelectorAll('*').forEach((el) => {
      Array.from(el.attributes).forEach((a) => {
        const name = a.name.toLowerCase();
        const val = a.value.replace(/[\s\u0000-\u001f]/g, '').toLowerCase();
        if (name.startsWith('on') || name === 'srcdoc'
          || (['href', 'src', 'xlink:href', 'action', 'formaction', 'background', 'poster'].includes(name)
            && (val.startsWith('javascript:') || val.startsWith('vbscript:') || val.startsWith('data:text')))
          || (['values', 'to', 'from', 'by'].includes(name) && (val.includes('javascript:') || val.includes('vbscript:')))) {
          el.removeAttribute(a.name);
        }
      });
    });
    return doc.body.innerHTML;
  }

  /* -------------------------------------------------------------- toast -- */
  const toastEl = document.createElement('div');
  toastEl.className = 'toast';
  toastEl.id = 'toast';
  toastEl.setAttribute('role', 'status');
  let toastTimer;
  function toast(m) {
    toastEl.classList.remove('act');
    toastEl.textContent = m;
    toastEl.classList.add('on');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('on'), 2400);
  }

  // SM21: a senses gesture's toast offers Undo for a while.
  function toastUndo(m) {
    toastEl.innerHTML = `<span>${esc(m)}</span><button data-act="s-undo">Undo</button>`;
    toastEl.classList.add('on', 'act');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('on', 'act'), 4500);
  }

  /* ------------------------------------------------------------- audio -- */
  // One player for the editor's selection, one for previews (candidates,
  // merge takes, reuse rows). Kept outside the DOM so a re-render never
  // interrupts playback.
  const PLAYER = new Audio();
  const PREVIEW = new Audio();
  PREVIEW.preload = 'none';
  let playRaf = null;
  const waveCache = {}; // sha -> 'loading' | { dur, peaks|null }
  const durCache = {}; // url -> seconds | 'loading'

  function stopAudio() {
    PLAYER.pause();
    PREVIEW.pause();
    if (playRaf) cancelAnimationFrame(playRaf);
    playRaf = null;
    S.playKey = null;
  }
  function metaDuration(url) {
    return new Promise((resolve) => {
      const a = new Audio();
      a.preload = 'metadata';
      const done = (v) => { a.src = ''; resolve(v); };
      a.addEventListener('loadedmetadata', () => done(Number.isFinite(a.duration) ? a.duration : 0), { once: true });
      a.addEventListener('error', () => done(0), { once: true });
      setTimeout(() => done(0), 15000);
      a.src = url;
    });
  }
  function durationOf(url) {
    const d = durCache[url];
    if (d === undefined) {
      durCache[url] = 'loading';
      metaDuration(url).then((v) => { durCache[url] = v; scheduleRender(); });
      return null;
    }
    return d === 'loading' ? null : d;
  }
  async function loadWave(sha) {
    if (!sha || waveCache[sha]) return;
    waveCache[sha] = 'loading';
    try {
      const buf = await (await fetch(blobUrl(sha))).arrayBuffer();
      const AC = window.AudioContext || window.webkitAudioContext;
      const ctx = new AC();
      const dec = await ctx.decodeAudioData(buf);
      if (ctx.close) ctx.close();
      const data = dec.getChannelData(0);
      const bars = 64;
      const step = Math.max(1, Math.floor(data.length / bars));
      const peaks = [];
      for (let i = 0; i < bars; i += 1) {
        let m = 0;
        for (let j = 0; j < step; j += 1) { const v = Math.abs(data[i * step + j] || 0); if (v > m) m = v; }
        peaks.push(m);
      }
      const mx = Math.max(...peaks) || 1;
      waveCache[sha] = { dur: dec.duration, peaks: peaks.map((p) => p / mx) };
    } catch {
      // A file the browser cannot decode still plays and trims: fall back to
      // the element's own metadata for the duration, with a flat waveform.
      waveCache[sha] = { dur: await metaDuration(blobUrl(sha)), peaks: null };
    }
    scheduleRender();
  }
  function previewToggle(key, url) {
    if (S.playKey === key) { stopAudio(); render(); return; }
    stopAudio();
    PREVIEW.src = url;
    S.playKey = key;
    PREVIEW.play().catch(() => { S.playKey = null; toast('Could not play that recording'); render(); });
    render();
  }
  PREVIEW.addEventListener('ended', () => { S.playKey = null; scheduleRender(); });

  /* ----------------------------------------------------------- the form -- */
  function normInfl(infl) {
    const out = {};
    Object.entries(infl || {}).forEach(([k, v]) => { out[k] = normalizeInflectionValue(k, v == null ? '' : String(v)); });
    return out;
  }
  // stabbur-senses-model: a sense is {definition: {lang: text}, complement?,
  // examples: [{nb, en?, de?}], provider?} (SM1); the form holds a deep copy.
  // `_id` is the editor's own handle on a sense (open rows, "Used ③",
  // drag targets); cleanSense never sends it.
  let senseSeq = 0;
  const nextSid = () => `s${++senseSeq}`;
  const copySense = (x) => ({
    ...x,
    _id: (x && x._id) || nextSid(),
    definition: { ...((x && x.definition) || {}) },
    examples: ((x && x.examples) || []).map((ex) => ({ ...ex })),
  });
  function formFrom(n) {
    return {
      text: n.text || '', type: n.type || 'word', pos: n.pos || '', headword: n.headword || '',
      inflections: normInfl(n.inflections), audio_blob: n.audio_blob || null, audio_sel_ms: n.audio_sel_ms || null,
      transcription: n.transcription || '',
      translations: (n.translations || []).map((t) => ({ lang: t.lang || '', text: t.text || '' })),
      senses: (n.senses || []).map(copySense),
      unsorted_examples: (n.unsorted_examples || []).map((ex) => ({ ...ex })),
      grammar_rule_id: n.grammar_rule_id ?? null,
      status: n.status || 'draft', source_lang: n.source_lang || 'no',
    };
  }
  // What a sense/example looks like on the wire: empty language lines
  // dropped, an empty complement ABSENT (SM-C10), an example without its
  // `nb` sentence not a value.
  const cleanLines = (o) => Object.fromEntries(Object.entries(o || {}).map(([k, v]) => [k, String(v ?? '').trim()]).filter(([, v]) => v));
  const cleanExample = (ex) => { const c = cleanLines(ex); return c.nb ? c : null; };
  function cleanSense(x) {
    const out = { definition: cleanLines(x.definition), examples: (x.examples || []).map(cleanExample).filter(Boolean) };
    if (x.complement && String(x.complement).trim()) out.complement = String(x.complement).trim();
    if (x.provider) out.provider = x.provider;
    return out;
  }
  const senseIsBlank = (x) => !Object.keys(x.definition).length && !x.examples.length && !x.complement;
  // What a save sends. Translations and examples are separate values end to
  // end; blank rows are simply not values. Inflections carry only the
  // current part of speech's fields — or, for a part of speech without a
  // paradigm, whatever was stored, untouched. So does a paradigm part of
  // speech typed into the custom field whose slots were never on screen
  // (`shapeSeen`): building the paradigm from those empty slots would wipe
  // the stored inflections on Save.
  function payload(f, withStatus) {
    let inflections;
    const unseen = E && E.shapeSeen !== f.pos;
    if (SHAPES[f.pos] && !unseen) {
      inflections = {};
      shapeKeys(f.pos).forEach((k) => {
        const v = normalizeInflectionValue(k, (f.inflections[k] || '').trim());
        if (v) inflections[k] = v;
      });
    } else {
      inflections = (E && E.stored && E.stored.inflections) || {};
    }
    const p = {
      text: f.text.trim(), type: f.type, pos: f.pos.trim() || null, headword: f.headword.trim() || null, inflections,
      audio_blob: f.audio_blob || null, audio_sel_ms: f.audio_blob ? (f.audio_sel_ms || null) : null,
      transcription: f.transcription.trim() || null,
      translations: f.translations.filter((t) => t.text.trim()).map((t) => ({ lang: (t.lang || '').trim(), text: t.text.trim() })),
      // Every field travels whatever the type (SM7: hidden, never deleted).
      senses: f.senses.map(cleanSense).filter((x) => !senseIsBlank(x)),
      unsorted_examples: f.unsorted_examples.map(cleanExample).filter(Boolean),
      grammar_rule_id: f.grammar_rule_id ?? null, source_lang: f.source_lang || 'no',
    };
    if (withStatus) p.status = f.status;
    return p;
  }
  const snapshot = (f, ctx) => JSON.stringify(payload(f, ctx === 'note'));

  function newEditor(ctx, note) {
    E = {
      ctx, id: note && note.id ? note.id : null, stored: note && note.id ? note : null,
      f: formFrom(note || {}), base: '', sim: [], simLoaded: false, dup: [], dupSig: null, dupSeq: 0,
      cands: {}, prov: {}, audioFrom: note && note.audio_blob ? 'stored' : '',
      headwordDirty: false, customPos: false, prefilling: false, seq: (E ? E.seq : 0) + 1,
      // stabbur-senses-model: the inflection gate (Item B) and the senses
      // editor's own state (Item C: open rows, taken suggestions, flash).
      gate: null, s1q: {}, pend: {},
      sx: { open: {}, used: {}, cg: {}, flash: null, undo: null },
    };
    clearInterval(gateTick);
    E.customPos = !!(E.f.pos && !POS.includes(E.f.pos));
    E.shapeSeen = E.f.pos; // the form's inflections are the stored ones
    E.base = snapshot(E.f, ctx);
    // AFTER the baseline, deliberately: a derived lemma has to count as an
    // unsaved edit, or Save would read "Saved" and the value would never
    // reach the database (design D2).
    deriveLemmaOnOpen();
    if (E.f.audio_blob) loadWave(E.f.audio_blob);
    S.tab = 'word'; S.dpop = false;
    checkIdentical(true);
    return E;
  }
  // The lemma leads every lemma-queried lookup (inflections, part of
  // speech), so it is derived when a note is OPENED — in all three contexts,
  // not only on the belt, where Prefill used to be the only way to reach a
  // lemma-less note. A lemma the operator has actually set (one that differs
  // from the raw text) is never touched.
  function deriveLemmaOnOpen() {
    if (!E) return;
    const raw = E.f.text;
    if (E.f.headword.trim() && E.f.headword.trim() !== raw.trim()) return;
    const guess = deriveLemmaGuess(raw);
    if (guess && guess !== E.f.headword.trim()) { E.f.headword = guess; E.prov.headword = 'derived from text'; }
  }
  // After a save or a merge: the stored row is the new baseline; everything
  // the session learned (candidates, provenance) stays.
  function rebase(note) {
    E.stored = note;
    E.id = note.id;
    const before = E.f.senses;
    E.f = formFrom(note);
    // Same senses, same order: keep their handles, so open rows and
    // "Used ③" marks survive a save.
    E.f.senses.forEach((x, i) => { if (before[i]) x._id = before[i]._id; });
    E.customPos = !!(E.f.pos && !POS.includes(E.f.pos));
    E.shapeSeen = E.f.pos;
    E.base = snapshot(E.f, E.ctx);
    E.dupSig = null; // re-ask: a save or merge can change who is identical
    if (E.f.audio_blob) loadWave(E.f.audio_blob);
  }
  const isDirty = () => !!E && snapshot(E.f, E.ctx) !== E.base;

  // stabbur-duplicates D1/D4: the identical set behind the editor banner.
  // Asked by VALUE (text, type, inflections as the form holds them right
  // now, the note's own id excluded), so the banner follows every edit —
  // and a New note gets it before it is saved. Debounced; a stale answer
  // (the form moved on, or another note opened) is dropped.
  const identSig = () => {
    const p = payload(E.f, false);
    return JSON.stringify([E.id, p.text, p.type, p.source_lang, p.inflections]);
  };
  let identTimer;
  function checkIdentical(now) {
    if (!E) return;
    const sig = identSig();
    if (sig === E.dupSig) return;
    E.dupSig = sig;
    clearTimeout(identTimer);
    if (now) loadIdentical(); else identTimer = setTimeout(loadIdentical, 300);
  }
  async function loadIdentical() {
    if (!E) return;
    const e0 = E; const seq = ++E.dupSeq;
    const p = payload(E.f, false);
    if (!p.text) { if (E.dup.length) { E.dup = []; S.dpop = false; if (S.sheet && S.sheet.kind === 'dups') S.sheet = null; scheduleRender(); } return; }
    const r = await api('/api/notes/identical', jsonReq('POST', { id: E.id, text: p.text, type: p.type, source_lang: p.source_lang, inflections: p.inflections }));
    if (E !== e0 || seq !== E.dupSeq || r.status !== 200) return;
    const before = JSON.stringify(E.dup.map((m) => [m.id, m.text, m.status, m.reason]));
    E.dup = r.body;
    if (!E.dup.length) { S.dpop = false; if (S.sheet && S.sheet.kind === 'dups') S.sheet = null; }
    if (before !== JSON.stringify(E.dup.map((m) => [m.id, m.text, m.status, m.reason]))) scheduleRender();
  }

  async function loadSimilar() {
    if (!E || !E.id) return;
    const e0 = E;
    const r = await api(`/api/notes/${E.id}/similar`);
    if (E !== e0) return;
    E.sim = r.status === 200 ? r.body : [];
    E.simLoaded = true;
    scheduleRender();
  }

  /* --------------------------------------------------------- markers -- */
  const hasText = (s) => !!(s && String(s).trim());
  // The same fields routes/notes.py's completeness counts, per type (SM5).
  // A verb's four participles do not count: a carried particle has none.
  const COMPLETE_KEYS = (pos) => (pos === 'verb' ? shapeKeys(pos).slice(0, 4) : shapeKeys(pos));
  function groups(f) {
    const has = (field) => typeHas(field, f.type);
    const w = [hasText(f.text), hasText(f.type)];
    if (has('headword')) {
      w.push(hasText(f.pos), hasText(f.headword));
      if (PARADIGM_POS.includes(f.pos)) w.push(COMPLETE_KEYS(f.pos).every((k) => hasText(f.inflections[k])));
    }
    const s = [!!f.audio_blob, ...(has('transcription') ? [hasText(f.transcription)] : [])];
    const m = [
      ...(has('senses') ? [f.senses.length > 0] : []),
      ...(has('translations') ? [f.translations.some((t) => hasText(t.text))] : []),
    ];
    const g = f.type === 'grammar' ? [f.grammar_rule_id != null] : [];
    const c = (a) => [a.filter(Boolean).length, a.length];
    return { word: c(w), sound: c(s), meaning: c(m), grammar: g.length ? c(g) : [f.grammar_rule_id != null ? 1 : 0, 0] };
  }
  function mkr(gk, f) {
    if (gk === 'word' && gateOpen()) return '<span class="mk gate" title="at the gate"></span>';
    const [d, t] = groups(f)[gk];
    if (gk === 'grammar' && t === 0) return f.grammar_rule_id != null ? '<span class="mk full" title="linked"></span>' : '<span class="mk opt" title="optional"></span>';
    return d === t ? '<span class="mk full" title="complete"></span>' : `<span class="mk" title="missing something">${d}/${t}</span>`;
  }
  function refreshMarkers() {
    if (!E) return;
    app.querySelectorAll('[data-mk]').forEach((el) => { el.innerHTML = mkr(el.dataset.mk, E.f); });
  }
  function refreshSave() {
    if (!E || E.ctx !== 'note') return;
    const b = app.querySelector('#savebtn');
    if (!b) return;
    const d = isDirty();
    b.classList.toggle('clean', !d);
    b.innerHTML = d ? '<span class="dirty"></span>Save' : 'Saved';
  }
  function afterEdit() { refreshMarkers(); refreshSave(); checkIdentical(); }

  /* ------------------------------------------------------ suggestions -- */
  // The operator's target languages, with the same fallback the lookups and
  // the prefill walk use, so "which languages" is answered in one place.
  const targetLangs = () => {
    const l = settings().default_target_langs || [];
    return l.length ? l : ['en', 'de'];
  };
  // design D4: translations are ordered per target language, under
  // "translations:<lang>". Every other kind keeps one list.
  const trKey = (lang) => `translations:${lang}`;
  function kindProviders(kind, lang) {
    const prefs = settings().providers || {};
    if (kind === 'stt' && !prefs.stt) {
      const list = (S.catalog && S.catalog.stt) || [];
      return { enabled: list, off: 0, links: [] };
    }
    const key = kind === 'translations' ? trKey(lang || targetLangs()[0]) : PREF_KIND[kind];
    // The plain `translations` preference is the seed the server resolves a
    // language's list from; falling back to it here too keeps the sheet
    // sane in the one frame before the first settings read lands.
    const info = prefs[key] || prefs[PREF_KIND[kind]] || { order: [], disabled: [] };
    const dis = new Set(info.disabled || []);
    const order = info.order || [];
    let enabled = order.filter((p) => !dis.has(p));
    let links = [];
    if (kind === 'audio') {
      enabled = enabled.filter((p) => !LINKP.includes(p));
      const li = prefs.links || { order: [], disabled: [] };
      links = (li.order || []).filter((p) => !(li.disabled || []).includes(p));
    }
    return { enabled, off: order.filter((p) => dis.has(p)).length, links };
  }
  // The providers a KIND needs boxes and answers for. Translations are the
  // union across the target languages, in first-appearance order: one box
  // per provider, asked once, rendered under every language that enables it.
  function enabledFor(kind) {
    if (kind !== 'translations') return kindProviders(kind).enabled;
    const out = [];
    targetLangs().forEach((lang) => kindProviders('translations', lang).enabled.forEach((p) => { if (!out.includes(p)) out.push(p); }));
    return out;
  }
  // Which of the target languages this provider is enabled for.
  const langsFor = (p) => targetLangs().filter((lang) => kindProviders('translations', lang).enabled.includes(p));
  // editor-session-hygiene D1: each kind queries from one named field.
  // stabbur-senses-model SM13/SM14: a kind run at Stage 1 of the gate
  // queries the text AS WRITTEN (`E.s1q`, no part-of-speech hint); every
  // other headword-led lookup on a word note queries the AGREED headword,
  // a noun with its article (`en tank`) as smia's gender hint.
  const HEADWORD_KINDS = ['ipa', 'audio', 'definitions', 'expressions'];
  function agreedQuery() {
    const f = E.f; const hw = f.headword.trim();
    if (!hw) return f.text.trim();
    const art = f.pos === 'substantiv' ? String(f.inflections.article || '').trim() : '';
    return art && !hw.toLowerCase().startsWith(`${art.toLowerCase()} `) ? `${art} ${hw}` : hw;
  }
  const atStage1 = (kind) => !!(E && E.s1q && E.s1q[kind] !== undefined);
  function defaultQuery(kind) {
    const f = E.f;
    if (atStage1(kind)) return E.s1q[kind];
    if (kind === 'inflections') return f.headword.trim();
    if (kind === 'pos') return f.headword.trim() || f.text.trim();
    if (HEADWORD_KINDS.includes(kind) && typeHas('headword')) return agreedQuery();
    if (kind === 'audio') return deriveExamplesQuery(f.text.trim());
    if (kind === 'stt') return 'current audio';
    return f.text.trim();
  }

  // Identical lookups are shared (part of speech and inflections ask the
  // same question), and a sheet reopened for an unchanged query answers from
  // here. `force` is the operator's explicit rerun, which also tells smia
  // to bypass its cache (design D5 of lemma-first-suggestions).
  const lookupCache = new Map();
  function enrich(apiKind, provider, fields, force) {
    const key = JSON.stringify([apiKind, provider, fields]);
    if (!force && lookupCache.has(key)) return lookupCache.get(key);
    const p = api(`/api/enrich/${apiKind}`, jsonReq('POST', { ...fields, provider, ...(force ? { forceRefresh: true } : {}) }));
    lookupCache.set(key, p);
    p.then((r) => { if (r.status !== 200) lookupCache.delete(key); });
    return p;
  }

  // One provider's answer for one kind, normalised to a list of candidate
  // objects with a display value `v`.
  // stabbur-senses-model: every lookup sends smia's request shape —
  // `{query, lang, pos?}` (inflections never `lemma`; IPA and audio carry the
  // note's part of speech as smia's ordering hint, SM14), and translations
  // `{query, lang_from, lang_to}` with NO pos (smia refuses it, SM33).
  async function providerLookup(kind, p, q, force) {
    const lang = smiaLang(E.f.source_lang);
    // A Stage-1 lookup runs before any part of speech is agreed (SM13).
    const posHint = E.f.pos && POS.includes(E.f.pos) && !atStage1(kind) ? { pos: E.f.pos } : {};
    if (kind === 'stt') {
      if (!E.f.audio_blob) return { list: [], note: 'No audio to transcribe yet' };
      const r = await api('/api/enrich/stt', jsonReq('POST', { provider: p, audio_blob: E.f.audio_blob, lang }));
      if (r.status !== 200 || typeof (r.body && r.body.text) !== 'string') return { list: [], error: errMsg(r, 'Transcription failed') };
      return { list: r.body.text.trim() ? [{ v: r.body.text.trim(), ctx: 'from current audio' }] : [] };
    }
    if (!q) return { list: [] };
    if (kind === 'translations') {
      // Only the languages whose own order enables this provider (D4).
      const langs = langsFor(p);
      if (!langs.length) return { list: [] };
      const answers = await Promise.all(langs.map((to) => enrich('translations', p, { query: q, lang_from: lang, lang_to: to }, force)));
      const list = [];
      // Per language, so that a 502 on de alone is reported in the de group
      // rather than showing there as "nothing for this word".
      const errs = {};
      let failed = 0;
      answers.forEach((r, i) => {
        if (r.status !== 200 || !r.body || !Array.isArray(r.body.candidates)) {
          failed += 1;
          errs[langs[i]] = errMsg(r, 'Lookup failed');
          return;
        }
        // SM33: a machine provider answers one `{text}` — the whole text's
        // translation, taken as it is.
        const seen = new Set();
        r.body.candidates.forEach((c) => {
          const v = (c.text || '').trim();
          if (!v || seen.has(v)) return;
          seen.add(v);
          list.push({ lang: langs[i], v, ctx: '' });
        });
      });
      if (failed === langs.length) return { list: [], errs, error: errMsg(answers[0], 'Lookup failed') };
      return { list, errs };
    }
    if (kind === 'audio' && LINKP.includes(p)) {
      // ONE /links call answers every link provider (shared via the cache).
      const r = await enrich('links', undefined, { query: q, lang }, force);
      if (r.status !== 200 || !r.body) return { list: [], error: errMsg(r, 'Lookup failed') };
      const hit = (r.body.links || []).find((l) => l.provider === p);
      return { list: [], url: hit ? hit.url : null };
    }
    // `pos` asks WHICH part of speech, so it sends no hint of its own.
    const fields = kind === 'pos' ? { query: q, lang } : { query: q, lang, ...posHint };
    const r = await enrich(API_KIND[kind], p, fields, force);
    if (r.status !== 200 || !r.body) return { list: [], error: errMsg(r, 'Lookup failed') };
    const b = r.body;
    if (kind === 'audio' && Array.isArray(b.candidates) && !b.candidates.length && b.url) return { list: [], url: b.url };
    if (kind === 'ipa' && b.mode === 'per_word') {
      const list = [];
      if (b.joined) list.push({ asm: true, v: b.joined, ctx: 'assembled from single words' });
      (b.tokens || []).forEach((t) => {
        const cs = Array.isArray(t.candidates) ? t.candidates : [];
        if (!cs.length) list.push({ gap: true, token: t.text });
        cs.forEach((c) => list.push({ v: c.ipa || c.phonemic || c.phonetic || '', ctx: [t.text, c.variety].filter(Boolean).join(' · ') }));
      });
      return { list, tokens: b.tokens || [], joined: b.joined || null, perWord: true };
    }
    const cs = Array.isArray(b.candidates) ? b.candidates : [];
    // SM19/SM24: smia's `/definitions` answer — candidates
    // `{entry, pos, gender?, definitions: [sense]}`, the leading (pos,
    // gender) group first. Each sense gets a stable id (provider, candidate,
    // sense) the sheet's Use / drag / "Used ③" marking key on. `labels` ride
    // along for the sheet row only and are never copied into a note.
    if (kind === 'definitions') {
      const cands = cs.map((cd, ci) => ({
        key: `${p}-${ci}`, provider: p, entry: cd.entry || b.headword || q, pos: cd.pos || '', gender: cd.gender || '',
        senses: (cd.definitions || cd.senses || []).map((x, si) => ({
          id: `${p}-${ci}-${si}`, provider: p, def: { ...(x.definition || {}) },
          examples: (x.examples || []).filter((ex) => ex && ex.nb).map((ex) => ({ ...ex })),
          labels: Array.isArray(x.labels) ? x.labels : [], complement: x.complement || '',
        })),
      }));
      return { list: cands.flatMap((c) => c.senses), cands };
    }
    if (kind === 'ipa') return { list: cs.map((c) => ({ v: c.ipa || c.phonemic || c.phonetic || '', ctx: [c.dialect, c.place].filter(Boolean).join(' · ') })) };
    // inflections-afterfixes: a candidate is {headword, pos (scalar), paradigm}.
    if (kind === 'inflections') return { list: cs.map((c) => ({ v: c.paradigm || {}, pos: c.pos, headword: c.headword, ctx: [c.headword, c.pos].filter(Boolean).join(' · ') })) };
    if (kind === 'pos') {
      const seen = new Set();
      const list = [];
      cs.forEach((c) => {
        const mapped = canonicalPos(c.pos);
        const key = mapped || `raw:${c.pos}`;
        if (seen.has(key)) return;
        seen.add(key);
        list.push({ v: mapped, raw: c.pos, ctx: mapped ? [c.headword, c.pos].filter(Boolean).join(' · ') : `${c.pos || '—'} · no canonical part of speech` });
      });
      return { list };
    }
    // stabbur-small-fixes D1: a provider's `voice` (Pygmalion's dialect,
    // "Oslo", "Bergen", …) is the candidate's grey context line, after its
    // context when it has one ("ei avis · Oslo"). Any provider, no
    // branching; a candidate without a voice keeps no context line.
    // tts-afterfixes: {transcript, sha256 | audio:true, dialect?, place?,
    // voice?, senses?, pos?: [..]}. Only a recording with bytes (`sha256`)
    // is listed here; supersets (`audio: true`) are Item D's on-demand rows.
    if (kind === 'audio') {
      return {
        list: cs.filter((c) => c.sha256).map((c) => ({
          sha: c.sha256,
          v: c.transcript || q,
          tag: Array.isArray(c.pos) && c.pos.includes(E.f.pos) ? E.f.pos : (Array.isArray(c.pos) ? c.pos[0] : null),
          ctx: [c.dialect, c.place, c.voice].filter(Boolean).join(' · '),
        })),
      };
    }
    return { list: [] };
  }

  // Runs a kind's providers (all, or one) into E.cands[kind]. Every box
  // renders as its answer arrives.
  async function fetchKind(kind, opts = {}) {
    if (!E) return null;
    const e0 = E;
    if (kind === 'stt') await loadCatalog();
    const st = E.cands[kind] || (E.cands[kind] = { q: defaultQuery(kind), pq: {}, pc: {}, pqOpen: {}, P: {}, edited: false });
    if (!st.pc) st.pc = {};
    if (opts.q !== undefined) st.q = opts.q;
    const { links } = kindProviders(kind);
    const targets = opts.only ? [opts.only] : enabledFor(kind).concat(links);
    if (!opts.only) st.fetched = true;
    // One promise PER PROVIDER, recorded on `st.W`, so a prefill step can
    // wait for exactly the provider it is about to use instead of for every
    // enabled provider of the kind (design D1). Nothing here rejects: a
    // failed lookup becomes that provider's own `error`.
    st.W = st.W || {};
    const tasks = targets.map((p) => {
      const own = st.pq[p] !== undefined && st.pq[p].trim() ? st.pq[p].trim() : null;
      const q = own || st.q.trim();
      st.P[p] = { ...(st.P[p] || {}), loading: true, query: q };
      const task = (async () => {
        let res;
        try { res = await providerLookup(kind, p, q, !!opts.force); } catch (err) { res = { list: [], error: err.message }; }
        if (E !== e0) return;
        st.P[p] = { ...res, loading: false, query: q };
        scheduleRender();
      })();
      st.W[p] = task;
      return task;
    });
    scheduleRender();
    await Promise.all(tasks);
    return st;
  }
  // The answers a prefill can use as they stand: asked for the field's
  // current default query (and, for examples, at the current count).
  //
  // IN-FLIGHT COUNTS AS READY. It did not before, which mattered once
  // prefill stopped waiting for whole kinds: every step now starts its own
  // kind, and a step that treated a lookup already in flight as "not ready"
  // would ask every provider a second time.
  function kindReady(st, kind, q, force) {
    if (force || !st || !st.fetched || st.q !== q) return false;
    return enabledFor(kind).every((p) => st.P[p] && st.P[p].query === q);
  }
  // Synchronous: starts the lookup if one is needed and returns the state
  // at once, with `st.W[p]` already holding each provider's promise. Not
  // awaited, because waiting for the whole kind is exactly what design D1
  // removes.
  function kindState(kind, force) {
    const q = defaultQuery(kind);
    const st = E.cands[kind];
    if (kindReady(st, kind, q, force)) return st;
    // A forced prefill is a genuine re-ask, never a replay of what is
    // already held: `force` makes the lookup bypass both this session's
    // cache and smia's (design D7).
    if (st) { st.pq = {}; st.pc = {}; st.pqOpen = {}; st.edited = false; }
    fetchKind(kind, { q, force: !!force });
    return E.cands[kind];
  }
  // design D1: walk the enabled providers IN THE OPERATOR'S ORDER, waiting
  // for each in turn, and take the first that answers with a usable value.
  // A provider lower down that happened to answer first is never used while
  // one above it is still pending — the operator's ruling, verbatim: "it
  // should never violate picking the suggestion of the top provider, even if
  // the providers below have finished early".
  // `started` is passed when the caller has already begun the kind's
  // lookup — translations walks three languages at once, and without it
  // each of them would start its own forced fetch, asking every provider
  // again with the cache bypassed.
  async function walkKind(kind, force, pick, lang, started) {
    const st = started || kindState(kind, force);
    for (const p of kindProviders(kind, lang).enabled) {
      await (st.W ? st.W[p] : undefined);
      if (!E || E.cands[kind] !== st) return null;
      const P = st.P[p];
      if (!P || P.error || P.loading) continue;
      const v = pick(P, p);
      if (v !== null && v !== undefined && v !== false) return { p, P, v };
    }
    return null;
  }
  function ccount(kind) {
    const st = E && E.cands[kind];
    if (!st) return 0;
    return enabledFor(kind).reduce((a, p) => a + ((st.P[p] && st.P[p].list) || []).filter((c) => !c.gap).length, 0);
  }

  /* ------------------------------------------------------- render util -- */
  const sgb = (kind) => {
    const c = ccount(kind);
    return `<button class="sg" data-act="sheet" data-kind="${kind}" aria-label="Suggest ${KINDS[kind]}" title="Suggest ${KINDS[kind].toLowerCase()}">${ic('spark')}${c ? `<b>${c}</b>` : ''}</button>`;
  };
  // stabbur-senses-model SM16: no provider badge and no stage marker beside
  // a field label, anywhere. Provenance stays where the model stores it.
  const lab = (txt, kind, forId, extra = '') => `<div class="fl"><label ${forId ? `for="${forId}"` : ''}>${txt}</label>${extra}<span class="grow"></span>${kind ? sgb(kind) : ''}</div>`;
  const pickBtn = (k, label, cls, extra = '') => `<button class="${cls}" data-act="pick" data-pick="${esc(k)}" ${extra} aria-haspopup="listbox">${label}</button>`;

  /* ---------------------------------------------- the inflection gate -- */
  // stabbur-senses-model Item B, implemented 1-1 from mockups/
  // stabbur-gate.html v3. On a word note every Prefill first shows smia's
  // `/inflections` candidates for the text AS WRITTEN in the existing
  // inflection-suggestion row (`.cd.inf`) and waits: Use another row, Edit
  // by hand, then Continue (or Enter, or the configured countdown) agrees a
  // headword + part of speech + paradigm and starts Stage 2. The note's
  // text is never changed by the gate.
  const gateOn = () => typeHas('headword') && (settings().prefill || {}).inflection_gate !== false;
  const gateOpen = () => !!(E && E.gate && E.gate.open);
  const RING = 2 * Math.PI * 8;
  function gateRing() {
    const G = E.gate;
    if (!G.run) return '';
    const off = RING * (1 - G.left / G.delay);
    return `<span class="rg" aria-label="continues in ${G.left} seconds"><svg viewBox="0 0 20 20" aria-hidden="true"><circle class="tr" cx="10" cy="10" r="8" fill="none" stroke-width="2"/><circle class="ar" data-ring cx="10" cy="10" r="8" fill="none" stroke-width="2" stroke-linecap="round" stroke-dasharray="${RING.toFixed(2)}" stroke-dashoffset="${off.toFixed(2)}"/></svg><i data-cdt>${G.left}</i></span>`;
  }
  function paintRing() {
    const G = E && E.gate;
    if (!G) return;
    const r = app.querySelector('[data-ring]'); const t = app.querySelector('[data-cdt]');
    if (r) r.setAttribute('stroke-dashoffset', (RING * (1 - G.left / G.delay)).toFixed(2));
    if (t) t.textContent = G.left;
  }
  function gateRow(c, i) {
    const u = E.gate.sel === i;
    const order = shapeKeys(c.pos);
    const rows = Object.entries(c.par || {}).filter(([, v]) => hasText(v))
      .sort((a, b) => { const ia = order.indexOf(a[0]); const ib = order.indexOf(b[0]); return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib); })
      .map(([k, v]) => `<tr><th>${esc(shapeLabel(k))}</th><td>${esc(v)}</td></tr>`).join('');
    return `<div class="cd inf"><div class="v"><b>${esc(c.hw)}${c.pos ? `<span class="pm">${esc(POSAB[c.pos] || c.pos)}</span>` : ''}</b><table class="mt">${rows}</table></div><button class="use ${u ? 'done' : ''}" data-act="g-pick" data-v="${i}" aria-pressed="${u}">${u ? 'Used' : 'Use'}</button></div>`;
  }
  function gateHtml() {
    const G = E.gate;
    let body;
    if (G.mode === 'pick') {
      const own = G.cands.map((c, i) => [c, i]).filter(([c]) => c.note);
      const smia = G.cands.map((c, i) => [c, i]).filter(([c]) => !c.note);
      const box = (name, rows, extra = '') => `<div class="prv"><div class="prvh">${name}<span class="sp"></span><span class="c">${G.loading && !own.length && name === 'smia' ? '…' : `${rows.length} result${rows.length === 1 ? '' : 's'}`}</span></div>${rows.map(([c, i]) => gateRow(c, i)).join('')}${extra}</div>`;
      let tail = '';
      if (G.loading) tail = '<div class="skel"></div>';
      else if (G.error && !smia.length) tail = `<div class="err">${esc(G.error)}</div>`;
      else if (!smia.length) tail = `<div class="none">Nothing for “${esc(G.query)}”</div>`;
      body = (own.length ? box('note', own) : '') + box('smia', smia, tail);
    } else {
      const e = G.edit; const sh = SHAPES[e.pos];
      const menu = G.menu ? `<div class="menu" role="listbox" aria-label="Part of speech">${POS.map((p) => `<button class="mi" role="option" aria-checked="${p === e.pos}" data-act="g-setpos" data-v="${p}"><span class="ck">${p === e.pos ? ic('check') : ''}</span>${p}</button>`).join('')}</div>` : '';
      body = `<div class="gedit">
      <div class="f"><div class="fl"><label for="g-hw">Headword</label></div><input id="g-hw" class="in ghw" data-g="hw" value="${esc(e.hw)}" spellcheck="false"></div>
      <div class="f"><div class="fl"><span class="lb">Part of speech</span></div><div class="posw"><button class="selbtn${e.pos ? '' : ' none'}" data-act="g-posmenu" aria-haspopup="listbox" aria-expanded="${G.menu}"><span>${esc(e.pos || '—')}</span>${ic('caret')}</button>${menu}</div></div>
      <div class="f"><div class="fl"><span class="lb">Paradigm</span></div>${sh ? `<div class="para">${sh.map(([k, full]) => `<div class="f"><span class="k">${esc(full)}</span><input class="in" id="g-${esc(k)}" data-g="par" data-k="${esc(k)}" aria-label="${esc(full)}" value="${esc(e.par[k] || '')}" spellcheck="false"></div>`).join('')}</div>` : ''}</div>
    </div>`;
    }
    const side = G.mode === 'pick'
      ? `<button class="lnk" data-act="g-edit">${ic('pen')}Edit</button>`
      : `<button class="lnk" data-act="g-back">${ic('back')}smia</button>`;
    const ps = G.run ? `<button class="hold" data-act="g-stop" aria-label="Stop countdown" title="Stop countdown">${ic('pause')}</button>` : '';
    return `<div class="gate" role="group" aria-label="Inflection gate">${body}<div class="gf">${side}<span class="sp"></span>${ps}<button class="go" data-act="g-agree">${gateRing()}Continue <kbd>↵</kbd></button></div></div>`;
  }
  const reopenBtn = () => `<button class="sg" data-act="g-reopen" aria-label="Re-open gate" title="Re-open gate">${ic('rerun')}</button>`;

  /* ------------------------------------------------------------ editor -- */
  // A field a Prefill is still filling: the query it asked with over a
  // skeleton; while the gate is open, a Stage-2 field that is still empty
  // shows a quiet clock instead (gate mockup `pending()`).
  function pending(kind, rows, empty) {
    if (!empty) return '';
    if (E.pend[kind]) return `<div class="skq">${esc(defaultQuery(kind))}</div>${'<div class="skel"></div>'.repeat(rows)}`;
    if (gateOpen() && stageOf(kind) === 2) return `<div class="waitf" title="after Continue">${ic('clock')}</div>`;
    return '';
  }
  function secWord() {
    const f = E.f;
    if (gateOpen()) {
      // Phone: a Stage-1 kind fills under the gate, in the Word tab.
      const s1 = S.vp === 'desktop' ? [] : STAGE_KINDS.filter((k) => stageOf(k) === 1 && kindApplies(k) && FIELD_HTML[k]);
      return gateHtml() + s1.map((k) => FIELD_HTML[k]()).join('');
    }
    const shape = SHAPES[f.pos];
    const custom = E.customPos;
    if (shape) E.shapeSeen = f.pos; // its slots are rendered below
    // With the gate on, the Word section is the agreed result and the gate
    // is re-opened from the section header; with it off, the part of
    // speech and the paradigm keep their own suggestion sheets.
    const sp = !gateOn();
    return `${S.vp === 'desktop' || !gateOn() ? '' : `<div style="display:flex;justify-content:flex-end;margin-bottom:-20px">${reopenBtn()}</div>`}
    <div class="f">${lab('Headword', null, 'f_headword')}<input class="in" id="f_headword" data-f="headword" value="${esc(f.headword)}" placeholder="dictionary form" spellcheck="false"></div>
    <div class="f">${lab('Part of speech', sp ? 'pos' : null)}
      ${custom ? `<input class="in" id="f_posc" data-f="posc" value="${esc(f.pos)}" placeholder="custom part of speech" aria-label="Custom part of speech">`
    : pickBtn('pos', `<span>${f.pos ? esc(f.pos) : '—'}</span>${ic('caret')}`, `selbtn${f.pos ? '' : ' none'}`)}</div>
    <div class="f">${lab('Paradigm', sp && shape ? 'inflections' : null)}
      ${shape ? `<div class="para">${shape.map(([k, l], i) => `<div class="f"><span class="k">${esc(l)}</span><input class="in" id="f_inf${i}" aria-label="${esc(l)}" data-f="infl" data-k="${esc(k)}" value="${esc(f.inflections[k] || '')}"></div>`).join('')}</div>`
    : `<div class="nopara">${f.pos ? `No paradigm for ${esc(f.pos)}` : 'Choose a part of speech to see its paradigm'}</div>`}</div>`;
  }
  function selection() {
    const f = E.f;
    const w = f.audio_blob ? waveCache[f.audio_blob] : null;
    const dur = w && w !== 'loading' ? w.dur || 0 : 0;
    const sel = f.audio_sel_ms;
    const a = dur && sel ? Math.max(0, Math.min(1, sel[0] / (dur * 1000))) : 0;
    const b = dur && sel ? Math.max(0, Math.min(1, sel[1] / (dur * 1000))) : 1;
    return { dur, a, b, peaks: w && w !== 'loading' ? w.peaks : null, loading: !w || w === 'loading' };
  }
  function wave(s) {
    const n = 64; const W = 640; const H = 56;
    let bars = '';
    for (let i = 0; i < n; i += 1) {
      const p = s.peaks ? s.peaks[i] || 0 : 0.12;
      const h = Math.max(3, (0.06 + 0.94 * p) * (H - 8));
      const x = i * (W / n) + 2; const fr = (i + 0.5) / n; const inS = fr >= s.a && fr <= s.b;
      bars += `<rect x="${x.toFixed(1)}" y="${((H - h) / 2).toFixed(1)}" width="5" height="${h.toFixed(1)}" rx="2" fill="${inS ? 'var(--accent)' : 'var(--wave)'}"/>`;
    }
    const ax = s.a * W; const bx = s.b * W;
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-label="Waveform with selection">
      <rect x="${ax}" y="0" width="${Math.max(0, bx - ax)}" height="${H}" fill="var(--accent-soft)"/>${bars}
      <rect x="${ax - 1}" y="0" width="2" height="${H}" fill="var(--accent)"/><rect x="${bx - 1}" y="0" width="2" height="${H}" fill="var(--accent)"/>
      <rect id="phd" x="-10" y="0" width="2" height="${H}" fill="var(--ink)"/></svg>`;
  }
  const msRange = (s) => `${Math.round(s.a * s.dur * 1000)}–${Math.round(s.b * s.dur * 1000)} ms`;
  const audioActions = () => `<div class="aacts"><button class="lnk" data-act="clip" ${S.clipBusy ? 'disabled' : ''}>${ic('clip')} ${S.clipBusy ? 'Fetching…' : 'Use URL from clipboard'}</button><button class="lnk" data-act="upload">${ic('up')} Upload file</button></div>${S.clipBusy && S.clipLog ? `<pre class="cliplog">${esc(S.clipLog)}</pre>` : ''}`;
  function fAudio() {
    const f = E.f;
    const s = f.audio_blob ? selection() : null;
    const wait = pending('audio', 2, !f.audio_blob);
    return `
    <div class="f">${lab('Audio', 'audio')}
      ${wait || (s ? `<div class="player"><button class="play" data-act="play" aria-label="Play selection">${ic(S.playKey === 'sel' ? 'pause' : 'play')}</button><div class="wv" id="wv">${wave(s)}</div></div>
      <div class="arange"><span id="arng">${s.loading ? 'loading…' : msRange(s)}</span>${s.loading ? '' : `<span>of ${s.dur.toFixed(2)} s</span>`}<span>· ${esc(E.audioFrom || 'stored')}</span></div>`
    : `<div class="noaudio">${ic('snd')} No audio yet</div>`)}
      ${wait ? '' : audioActions()}
    </div>`;
  }
  function fIPA() {
    if (!typeHas('transcription')) return '';
    const f = E.f;
    return `<div class="f">${lab('Pronunciation · IPA', 'ipa', 'f_ipa')}${pending('ipa', 1, !hasText(f.transcription)) || `<input class="in ipa" id="f_ipa" data-f="ipa" value="${esc(f.transcription)}" placeholder="/ … /" spellcheck="false">`}</div>`;
  }
  function secSound() { return fAudio() + fIPA(); }
  // stabbur-senses-model SM5: the grammar rule belongs to grammar notes
  // only. A rule linked to a note of another type stays stored (SM7) and
  // shows again if the type changes back; it is just not drawn.
  const showGrammarTab = () => E.f.type === 'grammar';
  /* ---------------------------------------------------- senses editor -- */
  // stabbur-senses-model Item C, implemented 1-1 from mockups/
  // stabbur-senses.html v4. The Meaning tab's Senses field: compact
  // numbered rows that open in place (every language line, EVERY example),
  // an inline complement token, hover-only × and handles, the Unsorted
  // tray, and smia's `/definitions` suggestions hidden until the sparkle.
  // A sense is `E.f.senses[i]` itself (SM1) plus the editor's `_id`.
  const SENSE_LANGS = ['nb', 'en', 'de'];
  const CIRC = '①②③④⑤⑥⑦⑧⑨⑩';
  const circ = (n) => CIRC[n - 1] || `(${n})`;
  const hasL = (d, l) => !!d && d[l] != null && String(d[l]).trim() !== '';
  const senseHead = (d) => (hasL(d, 'nb') ? ['nb', d.nb] : hasL(d, 'en') ? ['en', d.en] : hasL(d, 'de') ? ['de', d.de] : ['nb', '']);
  const sIdx = (id) => E.f.senses.findIndex((c) => c._id === id);
  const sCard = (id) => E.f.senses.find((c) => c._id === id);
  // SM23: the languages ticked for a provider in Settings → Definitions.
  // An unticked one is neither shown in that provider's box nor taken.
  const keptLangs = (p) => {
    const l = ((settings().definitions || {}).languages || {})[p];
    return Array.isArray(l) ? l : SENSE_LANGS;
  };
  function keptSug(x) {
    const k = keptLangs(x.provider); const def = {};
    SENSE_LANGS.forEach((l) => { if (hasL(x.def, l) && k.includes(l)) def[l] = x.def[l]; });
    const examples = (x.examples || []).map((e) => {
      const o = { nb: e.nb };
      SENSE_LANGS.forEach((l) => { if (l !== 'nb' && e[l] && k.includes(l)) o[l] = e[l]; });
      return o;
    });
    return { ...x, def, examples };
  }
  const sugHasDef = (x) => SENSE_LANGS.some((l) => hasL(x.def, l));
  const defSt = () => (E && E.cands.definitions) || null;
  function sugById(id) {
    const st = defSt();
    if (!st) return null;
    for (const p of Object.keys(st.P)) {
      const hit = ((st.P[p] && st.P[p].list) || []).find((x) => x.id === id);
      if (hit) return hit;
    }
    return null;
  }
  // SM21: a missing language is filled; one already present JOINS with
  // " / " (stays editable inline); examples are appended; the complement
  // is kept, else taken from the incoming sense. Labels never travel.
  function joinVal(cur, v) {
    if (!cur || !String(cur).trim()) return { v, changed: true };
    if (String(cur).split(' / ').map((x) => x.trim().toLowerCase()).includes(String(v).trim().toLowerCase())) return { v: cur, changed: false };
    return { v: `${cur} / ${v}`, changed: true };
  }
  function mergeInto(c, item) {
    const langs = []; const from = c.examples.length;
    SENSE_LANGS.forEach((l) => {
      if (!hasL(item.def, l)) return;
      const r = joinVal(c.definition[l], item.def[l]);
      if (r.changed) { c.definition[l] = r.v; langs.push(l); }
    });
    if (item.complement && !hasText(c.complement)) c.complement = item.complement;
    (item.examples || []).forEach((e) => {
      if (!c.examples.some((x) => String(x.nb || '').toLowerCase() === String(e.nb || '').toLowerCase())) c.examples.push({ ...e });
    });
    return { id: c._id, langs, ex: from };
  }
  function newSense(item, at) {
    const c = { _id: nextSid(), definition: {}, examples: (item.examples || []).map((e) => ({ ...e })) };
    if (item.complement) c.complement = item.complement;
    if (item.provider) c.provider = item.provider;
    SENSE_LANGS.forEach((l) => { if (item.def && item.def[l] != null) c.definition[l] = item.def[l]; });
    E.f.senses.splice(at == null ? E.f.senses.length : at, 0, c);
    return c;
  }
  function delSense(id) {
    E.f.senses = E.f.senses.filter((c) => c._id !== id);
    Object.keys(E.sx.used).forEach((k) => { if (E.sx.used[k] === id) delete E.sx.used[k]; });
  }
  const takeEx = (from, j) => (from === 'tray' ? E.f.unsorted_examples.splice(j, 1)[0] : sCard(from).examples.splice(j, 1)[0]);
  function sSnap() { E.sx.undo = JSON.stringify({ senses: E.f.senses, ux: E.f.unsorted_examples, used: E.sx.used }); }
  function sUndo() {
    if (!E || !E.sx.undo) return;
    const u = JSON.parse(E.sx.undo);
    E.f.senses = u.senses; E.f.unsorted_examples = u.ux; E.sx.used = u.used;
    E.sx.undo = null; E.sx.flash = null;
    toast('Undone');
  }
  let flashT = 0;
  function sFlash(f) {
    E.sx.flash = f;
    clearTimeout(flashT);
    const e0 = E;
    flashT = setTimeout(() => { if (E === e0) { E.sx.flash = null; scheduleRender(); } }, 2900);
  }
  // One gesture, from a click (Use menu, ⋯ menus) or a drop: `d` is what
  // moves (`sug`, `card`, `line`, `ex`), `z` where (`card:<id>`,
  // `gap:<index>`, `tray`).
  function sPerform(d, z) {
    const cut = z.indexOf(':');
    const zk = cut < 0 ? z : z.slice(0, cut); const zv = cut < 0 ? '' : z.slice(cut + 1);
    sSnap();
    if (d.kind === 'sug') {
      const raw = sugById(d.a);
      if (!raw) { E.sx.undo = null; return; }
      const it = keptSug(raw);
      if (zk === 'card') {
        const c = sCard(zv); const f = mergeInto(c, it);
        E.sx.used[it.id] = c._id; E.sx.open[c._id] = true; sFlash(f);
        toastUndo(`Merged into ${circ(sIdx(c._id) + 1)}`);
      } else {
        const c = newSense(it, +zv);
        E.sx.used[it.id] = c._id; sFlash({ id: c._id, langs: [], ex: 99 });
        toastUndo(`Added ${circ(sIdx(c._id) + 1)}`);
      }
    } else if (d.kind === 'card') {
      const from = sIdx(d.a); let to = +zv;
      if (from < to) to -= 1;
      if (from === to) { E.sx.undo = null; return; }
      const [c] = E.f.senses.splice(from, 1); E.f.senses.splice(to, 0, c);
      toastUndo(`Moved to ${circ(to + 1)}`);
    } else if (d.kind === 'line') {
      const src = sCard(d.a); const v = src.definition[d.b]; delete src.definition[d.b];
      if (zk === 'card') {
        const c = sCard(zv); E.sx.open[c._id] = true; sFlash(mergeInto(c, { def: { [d.b]: v } }));
        toastUndo(`${d.b} → ${circ(sIdx(c._id) + 1)}`);
      } else {
        const c = newSense({ def: { [d.b]: v } }, +zv); E.sx.open[c._id] = true; sFlash({ id: c._id, langs: [d.b], ex: 99 });
        toastUndo(`Split into ${circ(sIdx(c._id) + 1)}`);
      }
    } else if (d.kind === 'ex') {
      const e = takeEx(d.a, +d.b);
      if (zk === 'card') {
        const c = sCard(zv); c.examples.push(e); E.sx.open[c._id] = true; sFlash({ id: c._id, langs: [], ex: c.examples.length - 1 });
        toastUndo(`Example → ${circ(sIdx(c._id) + 1)}`);
      } else if (zk === 'tray') { E.f.unsorted_examples.push(e); toastUndo('Example → Unsorted'); }
      else { const c = newSense({ def: { nb: '' }, examples: [e] }, +zv); E.sx.open[c._id] = true; toastUndo(`New sense ${circ(sIdx(c._id) + 1)}`); }
    }
    afterEdit();
  }
  // SM19: the sparkle carries the number of unused candidates.
  function unusedSugs() {
    const st = defSt();
    if (!st) return 0;
    return enabledFor('definitions').reduce((a, p) => a + (((st.P[p] && st.P[p].list) || [])
      .filter((x) => !E.sx.used[x.id] && sugHasDef(keptSug(x))).length), 0);
  }
  const sensesSg = () => { const n = unusedSugs(); return `<button class="sg" data-act="sheet" data-kind="definitions" aria-label="Suggest senses" title="Suggest senses">${ic('spark')}${n ? `<b>${n}</b>` : ''}</button>`; };
  function exRow(x, owner, j, hl) {
    const d = S.vp === 'desktop';
    return `<div class="ex2 ${hl ? 'hl' : ''}"><span class="eg" ${d ? `draggable="true" data-dg="ex:${owner}:${j}"` : ''}>${d ? ic('drag') : ''}</span>
    <div class="et"><span contenteditable="plaintext-only" spellcheck="false" data-ed="ex:${owner}:${j}">${esc(x.nb)}</span>${SENSE_LANGS.filter((l) => l !== 'nb' && x[l]).map((l) => `<small>${esc(x[l])}</small>`).join('')}</div>
    ${d ? `<button class="x" data-act="s-exdel" data-c="${owner}" data-i="${j}" aria-label="Remove example">${ic('x')}</button>` : `<button class="x" data-act="s-emenu" data-c="${owner}" data-i="${j}" aria-label="Move example">${ic('more')}</button>`}</div>`;
  }
  function senseRow(c, i) {
    const d = S.vp === 'desktop'; const open = !!E.sx.open[c._id];
    const fl = E.sx.flash && E.sx.flash.id === c._id ? E.sx.flash : null;
    const [hl, ht] = senseHead(c.definition);
    const others = SENSE_LANGS.filter((l) => l !== hl && c.definition[l] != null);
    const cpx = (open || hasText(c.complement)) ? `<span class="cpx" contenteditable="plaintext-only" spellcheck="false" data-ed="cpl:${c._id}" data-ph="+ complement" title="Complement">${esc(c.complement || '')}</span>` : '';
    const meta = `<span class="smt">${SENSE_LANGS.filter((l) => l !== hl && hasL(c.definition, l)).join(' ')}${c.examples.length ? `<b class="exn">+${c.examples.length}</b>` : ''}</span>`;
    let body = '';
    if (open) {
      const lines = others.map((l) => `<div class="tl ${fl && fl.langs.includes(l) ? 'hl' : ''}"><span class="lang" ${d ? `draggable="true" data-dg="line:${c._id}:${l}"` : ''}>${l}</span><span class="v" contenteditable="plaintext-only" spellcheck="false" data-ed="def:${c._id}:${l}">${esc(c.definition[l])}</span><button class="x" data-act="s-ldel" data-c="${c._id}" data-l="${l}" aria-label="Remove ${l}">${ic('x')}</button></div>`).join('');
      const miss = SENSE_LANGS.filter((l) => c.definition[l] == null);
      body = `<div class="snb">${lines}${miss.length ? `<div class="addl">${miss.map((l) => `<button data-act="s-addlang" data-c="${c._id}" data-l="${l}">+ ${l}</button>`).join('')}</div>` : ''}
      <div class="exl">${c.examples.map((x, j) => exRow(x, c._id, j, fl && j >= fl.ex)).join('')}</div>
      <button class="add" data-act="s-exadd" data-c="${c._id}">+ Example</button></div>`;
    }
    return `<div class="sn ${open ? 'open' : ''} ${fl ? 'flash fading' : ''}" data-drop="card:${c._id}" data-card="${c._id}">
    ${d ? `<span class="gr" draggable="true" data-dg="card:${c._id}" aria-label="Reorder">${ic('drag')}</span>` : ''}
    <div class="snh" data-act="s-exp" data-c="${c._id}"><span class="nn">${i + 1}</span>
      <div class="snt ${fl && fl.langs.includes(hl) ? 'hl' : ''}">${hl !== 'nb' ? `<span class="hl2">${hl}</span>` : ''}<span class="d" ${open ? `contenteditable="plaintext-only" spellcheck="false" data-ed="def:${c._id}:${hl}"` : ''}>${esc(ht)}</span>${cpx}</div>
      ${meta}<button class="snk" data-act="s-cmenu" data-c="${c._id}" aria-label="Sense actions">${ic('more')}</button></div>
    ${body}</div>`;
  }
  function secSenses() {
    const f = E.f;
    const g = (i) => `<div class="gap" data-drop="gap:${i}"><span>${ic('plus')} New</span></div>`;
    const t = f.unsorted_examples;
    const wait = pending('definitions', 2, !f.senses.length);
    return `<div class="f"><div class="fl"><label>Senses</label><span class="grow"></span>${sensesSg()}</div>
    ${wait || `<div class="sns">${g(0)}${f.senses.map((c, i) => senseRow(c, i) + g(i + 1)).join('')}</div>
    <button class="add" data-act="s-add">+ Add sense</button>`}
    ${`<div class="tray ${t.length ? '' : 'empty'}" data-drop="tray"><div class="fl"><label>Unsorted</label><span class="mk">${t.length}</span></div>${t.map((x, j) => exRow(x, 'tray', j)).join('')}</div>`}</div>`;
  }

  /* --------------------------------------------- the Senses sheet (SM19) -- */
  // The existing suggestion sheet, docked to the side on desktop with no
  // scrim (the senses stay visible and accept drops). Grouped by Provider
  // (one box each, as every sheet) or by PoS·gender (SM22).
  function sugRow(x0, mark) {
    const x = keptSug(x0);
    if (!sugHasDef(x)) return '';
    const u = E.sx.used[x.id]; const n = u ? sIdx(u) + 1 : 0; const d = S.vp === 'desktop';
    const [hl, ht] = senseHead(x.def);
    const tr = SENSE_LANGS.filter((l) => l !== hl && hasL(x.def, l)).map((l) => `<i>${l}</i>${esc(x.def[l])}`).join(' &nbsp;');
    // SM24: labels are a picking aid, shown here only.
    const lx = [...x.labels.map(esc), x.complement ? `<span class="c">+ ${esc(x.complement)}</span>` : '', x.examples.length ? `<span class="c">${x.examples.length} ex</span>` : ''].filter(Boolean).join(' · ');
    // Phone: no drag; tapping the row opens the same action sheet as Use.
    return `<div class="cd sd ${u && n ? 'used' : ''}" ${d ? `draggable="true" data-dg="sug:${x.id}"` : `data-act="s-use" data-s="${esc(x.id)}"`}><div class="v">${mark ? `<span class="pmk">${esc(x.provider)}</span>` : ''}<b>${hl !== 'nb' ? `<span class="hl2">${hl}</span>` : ''}${esc(ht)}</b>${tr ? `<small class="tr">${tr}</small>` : ''}${lx ? `<small class="lx">${lx}</small>` : ''}</div>
    <button class="use ${u && n ? 'done' : ''}" data-act="s-use" data-s="${esc(x.id)}">${u && n ? `Used ${circ(n)}` : 'Use'}</button></div>`;
  }
  // A candidate group opens by default when it is the note's own part of
  // speech (the first group when the note has none, or none matches).
  function leadOpen(cands, cd) {
    const pos = E.f.pos;
    if (pos && cands.some((c) => c.pos === pos)) return cd.pos === pos;
    return cands[0] === cd;
  }
  function defProvBox(p, pi, st) {
    const R = st.P[p] || { loading: true };
    const cands = R.cands || [];
    const n = cands.flatMap((c) => c.senses).filter((x) => sugHasDef(keptSug(x))).length;
    let body = `<div class="prv"><div class="prvh"><span class="n">${pi + 1}</span>${esc(p)}<span class="lgs">${keptLangs(p).map((l) => `<span class="lg">${esc(l)}</span>`).join('')}</span><span class="sp"></span><span class="c">${R.loading ? '…' : `${n || 'no'} result${n === 1 ? '' : 's'}`}</span></div>`;
    if (R.loading) return `${body}<div class="skel"></div></div>`;
    if (R.error) return `${body}<div class="err">${esc(R.error)}</div></div>`;
    if (!n) return `${body}<div class="none">Nothing for “${esc(R.query || st.q)}”</div></div>`;
    cands.forEach((cd) => {
      const rows = cd.senses.map((x) => sugRow(x)).filter(Boolean);
      if (!rows.length) return;
      const o = E.sx.cg[cd.key] ?? leadOpen(cands, cd);
      body += `<button class="cg" data-act="s-cg" data-v="${esc(cd.key)}" aria-expanded="${o}">${ic('caret')}${cd.gender ? `<span class="art">${esc(cd.gender)}</span>` : ''}<b>${esc(cd.entry)}</b>${cd.pos ? `<span class="pm ${cd.pos === E.f.pos ? '' : 'off'}">${esc(POSAB[cd.pos] || cd.pos)}</span>` : ''}<span class="c">${rows.length}</span></button>${o ? rows.join('') : ''}`;
    });
    return `${body}</div>`;
  }
  function defPosBoxes(st) {
    const groups = new Map();
    enabledFor('definitions').forEach((p) => ((st.P[p] && st.P[p].cands) || []).forEach((cd) => {
      const k = `${cd.pos}|${cd.gender || ''}`;
      if (!groups.has(k)) groups.set(k, { pos: cd.pos, gender: cd.gender, key: `pos-${k}`, rows: [] });
      cd.senses.forEach((x) => groups.get(k).rows.push(x));
    }));
    const own = `${E.f.pos}|`;
    const keys = [...groups.keys()].sort((a, b) => (b.startsWith(own) ? 1 : 0) - (a.startsWith(own) ? 1 : 0));
    const loading = enabledFor('definitions').some((p) => !st.P[p] || st.P[p].loading);
    const out = keys.map((k) => {
      const g = groups.get(k); const rows = g.rows.map((x) => sugRow(x, true)).filter(Boolean);
      if (!rows.length) return '';
      const o = E.sx.cg[g.key] ?? (E.f.pos ? g.pos === E.f.pos : keys[0] === k);
      return `<div class="prv"><button class="prvh pgh2" data-act="s-cg" data-v="${esc(g.key)}" aria-expanded="${o}">${ic('caret')}${g.gender ? `<span class="art">${esc(g.gender)}</span>` : ''}${g.pos ? `<span class="pm ${g.pos === E.f.pos ? '' : 'off'}">${esc(POSAB[g.pos] || g.pos)}</span>` : ''}${esc(g.pos || '—')}<span class="sp"></span><span class="c">${rows.length} result${rows.length === 1 ? '' : 's'}</span></button>${o ? rows.join('') : ''}</div>`;
    }).join('');
    return out + (loading ? '<div class="skel"></div>' : '');
  }
  function sensesSheet() {
    const st = defSt() || { q: defaultQuery('definitions'), P: {} };
    const grp = (settings().definitions || {}).grouping === 'pos' ? 'pos' : 'provider';
    const enabled = enabledFor('definitions');
    let body = grp === 'pos' ? defPosBoxes(st) : enabled.map((p, pi) => defProvBox(p, pi, st)).join('');
    if (!enabled.length) body = '<div class="none" style="margin-top:14px">No definitions provider is switched on — Settings → Definitions.</div>';
    const seg = `<div class="seg sgg" role="group" aria-label="Group by">${[['provider', 'Provider'], ['pos', 'PoS']].map(([k, l]) => `<button data-act="s-grp" data-v="${k}" aria-pressed="${grp === k}">${l}</button>`).join('')}</div>`;
    const spinning = S.sheet.spin && enabled.some((p) => st.P[p] && st.P[p].loading);
    return `<div class="sheetwrap ${S.vp === 'desktop' ? 'dock' : ''} ${S.sheet.anim ? 'anim' : ''}"><div class="scrim" data-act="close"></div><div class="sheet" role="dialog" aria-label="Senses suggestions">
    <div class="grab"></div><div class="sh"><h3>Senses</h3><span class="sp"></span>${seg}<button class="ib" data-act="close" aria-label="Close">${ic('x')}</button></div>
    <div class="shq"><input class="in" id="shq" data-f="q" value="${esc(st.q)}" aria-label="Shared query" spellcheck="false"><button class="ib ${spinning ? 'spin' : ''}" data-act="rerun" aria-label="Run all providers again">${ic('rerun')}</button></div>
    <div class="shb">${body}<div class="shf">Order follows Settings · <button data-act="go" data-v="settings">Definitions</button></div></div></div></div>`;
  }
  // Use → Add as new / Merge into ①②… (SM20); a sense's and an example's
  // ⋯ menus. A popover by the button on desktop, an action sheet on phone.
  function sActItems() {
    const A = S.sact;
    if (A) {
      const u = E.sx.used[A.id];
      return [`<button class="mi act" data-act="s-new">${ic('plus')} Add as new ${circ(E.f.senses.length + 1)}</button>`,
        ...(E.f.senses.length ? ['<div class="mh">Merge into</div>'] : []),
        ...E.f.senses.map((c, i) => { const [, t] = senseHead(c.definition); return `<button class="mi" data-act="s-merge" data-v="${c._id}" ${u === c._id ? 'disabled' : ''}><span class="nn">${i + 1}</span><span class="tx"><b>${esc(t || '—')}</b>${u === c._id ? '<small>already here</small>' : ''}</span></button>`; })];
    }
    const m = S.spop;
    if (!m) return [];
    if (m.kind === 'card') {
      const c = sCard(m.c); if (!c) return [];
      const i = sIdx(m.c); const langs = SENSE_LANGS.filter((l) => hasL(c.definition, l));
      return [
        `<button class="mi" data-act="s-mv" data-v="-1" ${i === 0 ? 'disabled' : ''}>${ic('upa')} Move up</button>`,
        `<button class="mi" data-act="s-mv" data-v="1" ${i === E.f.senses.length - 1 ? 'disabled' : ''}>${ic('dna')} Move down</button>`,
        ...(langs.length > 1 ? langs.map((l) => `<button class="mi" data-act="s-split" data-l="${l}">${ic('split')} Split ${l.toUpperCase()} out</button>`) : []),
        '<div class="sep"></div>', `<button class="mi danger" data-act="s-cdel">${ic('trash')} Delete ${circ(i + 1)}</button>`];
    }
    if (m.kind === 'ex') {
      return ['<div class="mh">Move to</div>',
        ...E.f.senses.filter((c) => c._id !== m.c).map((c) => `<button class="mi" data-act="s-exto" data-v="${c._id}"><span class="nn">${sIdx(c._id) + 1}</span><span class="tx"><b>${esc(senseHead(c.definition)[1] || '—')}</b></span></button>`),
        m.c !== 'tray' ? `<button class="mi" data-act="s-exto" data-v="tray">${ic('tray')} Unsorted</button>` : '',
        `<button class="mi" data-act="s-exto" data-v="new">${ic('plus')} New sense</button>`,
        '<div class="sep"></div>', `<button class="mi danger" data-act="s-exdel" data-c="${m.c}" data-i="${m.i}">${ic('trash')} Delete</button>`];
    }
    return [];
  }
  function sOverlay() {
    if (!E || !editorCtx()) return '';
    const items = sActItems();
    if (!items.length) return '';
    const at = (S.sact || S.spop).at;
    if (S.vp === 'desktop' && at) return `<div class="menu" style="left:${at.x}px;top:${at.y}px;z-index:45">${items.join('')}</div>`;
    let hd = '';
    if (S.sact) {
      const raw = sugById(S.sact.id);
      if (raw) {
        const x = keptSug(raw); const [, t] = senseHead(x.def);
        hd = `<div class="sh" style="padding-bottom:2px"><span class="prov">${esc(x.provider)}</span><span class="sp"></span><button class="ib" data-act="s-close2" aria-label="Close">${ic('x')}</button></div><div class="asum"><b>${esc(t)}</b>${x.labels.length || x.complement ? `<small><i>${x.labels.map(esc).join(' · ')}</i>${x.complement ? ` + ${esc(x.complement)}` : ''}</small>` : ''}</div>`;
      }
    }
    if (!hd) hd = `<div class="sh"><span class="sp"></span><button class="ib" data-act="s-close2" aria-label="Close">${ic('x')}</button></div>`;
    return `<div class="sheetwrap" style="z-index:30"><div class="scrim" data-act="s-close2"></div><div class="sheet" role="dialog"><div class="grab"></div>${hd}<div class="acts">${items.join('')}</div></div></div>`;
  }
  function sAnchor(b) {
    const r = b.getBoundingClientRect(); const a = app.getBoundingClientRect(); const w = 240;
    return { x: Math.max(8, Math.min(r.right - a.left - w, a.width - w - 8)), y: Math.max(8, Math.min(r.bottom - a.top + 4, a.height - 320)) };
  }
  // The stage seam: the fields a Stage-1 kind fills under the gate on phone
  // (and which `pending()` guards). Item D/F add theirs here.
  const FIELD_HTML = { ipa: fIPA, audio: fAudio, definitions: secSenses };
  function secTranslations() {
    const f = E.f;
    return `<div class="f">${lab('Translations', 'translations')}
      <div class="rows">${f.translations.map((t, i) => `<div class="row">${pickBtn(`trl:${i}`, esc(t.lang || '—'), 'lang', `aria-label="Language ${esc(t.lang)}"`)}<input class="in" data-f="trt" data-i="${i}" value="${esc(t.text)}" aria-label="Translation"><button class="x" data-act="trdel" data-i="${i}" aria-label="Remove translation">${ic('x')}</button></div>`).join('') || '<div class="empty">No translations</div>'}</div>
      <button class="add" data-act="tradd">+ Add translation</button></div>`;
  }
  function secMeaning() {
    return `${typeHas('senses') ? secSenses() : ''}${typeHas('translations') ? secTranslations() : ''}`;
  }
  function ruleBtn() {
    const r = ruleById(E.f.grammar_rule_id);
    return pickBtn('rule', `<span>${r ? esc(r.title) : (E.f.grammar_rule_id != null ? `Rule #${E.f.grammar_rule_id}` : 'No rule linked')}</span>${ic('caret')}`, `selbtn${r || E.f.grammar_rule_id != null ? '' : ' none'}`);
  }
  function secGrammar() {
    const r = ruleById(E.f.grammar_rule_id);
    return `<div class="f"><div class="fl"><label>Grammar rule</label></div>${ruleBtn()}
      ${r ? `<div class="rule rhtml-inline">${sanitizeHtml(r.html)}</div><a class="add" href="#/grammar/${r.id}">Open rule</a>` : ''}</div>`;
  }

  function queueLabel(q) {
    if (!q) return 'No queue';
    if (q.adhoc) return q.name || 'These results';
    if (q.builtin) return { capture: 'Drafts · captures', import: 'Drafts · imports', manual: 'Drafts · manual' }[q.name] || `Drafts · ${q.name}`;
    return q.name;
  }
  function activeQueue() {
    if (T.adhoc) return T.adhoc;
    return T.queues.find((q) => q.id === T.selectedId) || null;
  }
  function headBelt() {
    const tot = T.queue.length;
    const pos = tot ? Math.min(T.index + 1, tot) : 0;
    return `<div class="belt">${pickBtn('queue', `${esc(queueLabel(activeQueue()))} ${ic('caret')}`, 'qbtn')}
      <span class="pos"><b>${pos}</b> / ${tot}</span></div><div class="track"><span style="width:${tot ? (pos / tot * 100).toFixed(1) : 0}%"></span></div>`;
  }
  const typePill = () => pickBtn('type', `${esc(E.f.type)} ${ic('caret')}`, 'tpill', 'title="Type"');
  const prefillBtn = () => `<button class="pfb ${E.prefilling ? 'spin' : ''}" data-act="prefill" aria-label="Prefill" title="Prefill: fill every empty field from the first provider">${ic('spark')}${S.vp === 'phone' ? '' : 'Prefill'}${S.vp === 'desktop' && E.ctx === 'triage' ? ' <kbd>L</kbd>' : ''}</button>`;
  function metaBits() {
    const bits = [];
    if (E.ctx === 'new') bits.push('New note');
    else {
      const st = E.ctx === 'note' ? E.f.status : (E.stored ? E.stored.status : 'draft');
      bits.push(`<span class="st ${st}">${st}</span>`);
    }
    if (E.f.pos) bits.push(esc(E.f.pos));
    if (E.id && S.copyOf[E.id]) bits.push(`copy of ${esc(S.copyOf[E.id])}`);
    return bits.join('<span class="dot"></span>');
  }
  /* ------------------------------------------- identical-note banner -- */
  // stabbur-duplicates D4: deliberately thin — texts only, first two then a
  // "+N" count. Everything else is behind it, in a popover (desktop) or a
  // bottom sheet (phone). A warning only: nothing here blocks Save/Ready.
  const qt = (s) => `“${esc(s)}”`;
  function dupReason(m) {
    const r = m.reason || {};
    if (r.kind === 'form_of') return `<q>${esc(r.form)}</q> is a form of <q>${esc(r.of)}</q> — ${esc(shapeLabel(r.slot || ''))} in its inflections`;
    return `Same text once case, <i>å</i>, articles (en/et/ei/den/det), <i>seg</i> and punctuation are ignored — both read <q>${esc(r.key || '')}</q>`;
  }
  function dupRows() {
    return E.dup.map((o) => {
      const tr = glossOf(o);
      // An unsaved New note has nothing to merge yet: Open only.
      const merge = E.id ? `<button class="lnk" data-act="dupmerge" data-v="${esc(o.id)}">${ic('merge')} Merge…</button>` : '';
      return `<div class="dm"><div class="dmt"><b>${esc(o.text)}</b><small><span class="st ${o.status}">${o.status}</span> · ${esc(o.type)}${o.pos ? ` · ${esc(o.pos)}` : ''}${tr ? ` · ${esc(tr)}` : ''}</small></div>
        <div class="dmr">${ic('info')}<span>${dupReason(o)}</span></div>
        <div class="dma"><a class="lnk" href="#/notes/${esc(o.id)}" target="_blank" rel="noopener">${ic('ext')} Open</a>${merge}</div></div>`;
    }).join('');
  }
  const DUP_FOOT = 'A warning only — Save and Mark ready are never blocked.';
  function dupBanner() {
    if (!E || !E.dup.length) return '';
    const names = E.dup.map((m) => m.text);
    const shown = names.slice(0, 2).map(esc).join(', ');
    const rest = names.length - 2;
    const open = S.dpop;
    const popHtml = open && S.vp === 'desktop' ? `<div class="duppop" role="dialog" aria-label="Identical notes">${dupRows()}<div class="dmf">${DUP_FOOT}</div></div>` : '';
    return `<div class="dupwrap"><button class="dupban" data-act="dpop" aria-expanded="${open}" aria-haspopup="dialog">
      <span class="ico">${ic('warn')}</span>
      <span class="t"><span class="lbl">Already exists:</span><span class="nm">${shown}</span>${rest > 0 ? `<span class="plus">+${rest}</span>` : ''}</span>
      <span class="cta"><span>${open ? 'Hide' : 'Details'}</span>${ic('caret')}</span></button>${popHtml}</div>`;
  }
  function dupsSheet() {
    return sheetShell('Already exists', 'Already exists', `<div class="shb">${dupRows()}<div class="shf">${DUP_FOOT}</div></div>`);
  }

  function editor() {
    const desk = S.vp === 'desktop';
    const sim = E.sim;
    const hwIn = `<textarea class="hw" id="f_text" data-f="text" rows="1" placeholder="Norwegian text" aria-label="Text" spellcheck="false">${esc(E.f.text)}</textarea>${sgb('stt')}`;
    const belt = E.ctx === 'triage' ? headBelt() : '';
    if (!desk) {
      // design D6: a filled accent badge, not a quiet outline chip — the
      // operator was missing these. Rendered only when there is a match.
      const chip = sim.length ? `<button class="chip simbadge" data-act="similar">${ic('merge', 's')} ${sim.length} similar</button>` : '';
      const showG = showGrammarTab();
      // SM5: the Word tab only on a word note, Grammar only on a grammar note.
      const tabs = [...(typeHas('headword') ? [['word', 'Word']] : []), ['sound', 'Sound'], ['meaning', 'Meaning'], ...(showG ? [['grammar', 'Grammar']] : [])];
      if (!tabs.some(([k]) => k === S.tab)) S.tab = tabs[0][0];
      const body = { word: secWord, sound: secSound, meaning: secMeaning, grammar: secGrammar }[S.tab]();
      const ban = dupBanner();
      return `<div class="wrap">${belt}${ban}
        <div class="eh" style="${ban ? 'padding-top:12px' : ''}"><div class="meta">${typePill()}${metaBits()}${chip}</div>
        <div class="hwrow">${hwIn}</div></div></div>
        <div class="tabs wrap" role="tablist" style="grid-template-columns:repeat(${tabs.length},1fr)">${tabs.map(([k, l]) => `<button role="tab" aria-selected="${S.tab === k}" data-act="tab" data-v="${k}">${l}<span data-mk="${k}">${mkr(k, E.f)}</span></button>`).join('')}</div>
        <div class="wrap"><div class="pane" role="tabpanel">${body}</div></div>`;
    }
    const r = ruleById(E.f.grammar_rule_id);
    const simline = sim.length
      ? `<button class="simbadge" data-act="similar">${ic('merge', 's')} ${sim.length} similar</button> ${sim.map((s) => `<button class="nm" data-act="similar" data-v="${esc(s.id)}">${esc(s.text)}</button>`).join('<span class="dotsep"></span>')} <button class="lnk" data-act="similar" style="margin-left:6px">${ic('merge')} Review &amp; merge</button>`
      : '<span style="color:var(--faint)">No similar notes</span>';
    const ban = dupBanner();
    return `<div class="wrap">${belt}${ban}
      <div class="dmeta" style="${ban ? 'padding-top:18px' : ''}"><div class="meta">${metaBits()}</div><div class="simline">${simline}</div></div>
      <div class="hwrow">${hwIn}${typePill()}</div>
      <div class="zones">
        ${typeHas('headword') ? `<section class="zone"><div class="zh">Word <span data-mk="word">${mkr('word', E.f)}</span><span class="sp"></span>${gateOn() && !gateOpen() ? reopenBtn() : ''}</div>${secWord()}</section>` : ''}
        <section class="zone"><div class="zh">Sound <span data-mk="sound">${mkr('sound', E.f)}</span></div>${secSound()}</section>
        <section class="zone meaning"><div class="zh">Meaning <span data-mk="meaning">${mkr('meaning', E.f)}</span></div>${secMeaning()}</section>
      </div>
      ${showGrammarTab() ? `<div class="gline"><span class="zh">Grammar <span data-mk="grammar">${mkr('grammar', E.f)}</span></span>${ruleBtn()}${r ? `<a class="add" style="padding:0" href="#/grammar/${r.id}">Open rule</a>` : ''}</div>
      ${r ? `<div class="gbody"><div class="rule">${sanitizeHtml(r.html)}</div></div>` : ''}` : ''}
    </div>`;
  }
  function editorPage(ctx) {
    if (ctx === 'triage' && !E) {
      const belt = T.queues.length || T.adhoc ? headBelt() : '';
      if (T.loading) return `<div class="wrap">${belt}<div class="loading">Loading the queue…</div></div>`;
      const q = activeQueue();
      const reviewed = T.history.length;
      return `<div class="wrap">${belt}<div class="done-state"><h2>${T.queue.length ? 'End of this queue' : 'Nothing in this queue'}</h2>
        <p>${q ? `“${esc(queueLabel(q))}” has ${T.queue.length ? 'no more notes after this one' : 'no notes matching it right now'}.` : 'There is no queue to work.'}${reviewed ? ` ${reviewed} reviewed this pass — Previous takes you back.` : ''}</p>
        <div style="display:flex;gap:8px;flex-wrap:wrap">${reviewed ? '<button class="btn-s" data-act="t-prev">Previous</button>' : ''}${pickBtn('queue', `Pick a queue ${ic('caret')}`, 'btn-s')}<a class="btn-p" href="#/new-note">${ic('plus')} New note</a></div></div></div>`;
    }
    if (!E) return `<div class="wrap"><div class="loading">${S.notFound ? 'This note does not exist (any more).' : 'Loading…'}</div></div>`;
    return editor();
  }

  /* -------------------------------------------------------------- bars -- */
  function bar(ctx) {
    const d = S.vp === 'desktop';
    if (ctx === 'triage') {
      return `<div class="bar"><div class="bari">
      <button class="ib del" data-act="t-del" aria-label="Delete">${ic('trash')}${d ? 'Delete <kbd>D</kbd>' : ''}</button>
      ${d ? `<button class="ib" data-act="t-skip" aria-label="Skip">${ic('skip')}Skip <kbd>S</kbd></button>` : ''}
      <button class="ib" data-act="t-prev" aria-label="Previous">${ic('prev')}${d ? 'Previous <kbd>T</kbd>' : ''}</button>
      ${d ? '<span class="sp"></span>' : ''}
      <button class="ib" data-act="menu" aria-label="More actions">${ic('more')}</button>
      ${prefillBtn()}
      <button class="pri" data-act="t-ready">Ready &amp; next <kbd>R</kbd></button></div></div>`;
    }
    if (ctx === 'note') {
      const dirty = isDirty();
      return `<div class="bar"><div class="bari">
      <button class="ib" data-act="go" data-v="notes" aria-label="Back to notes">${ic('back')}${d ? 'Notes' : ''}</button>
      <div class="stseg" role="group" aria-label="Status"><button data-act="status" data-v="draft" aria-pressed="${E.f.status === 'draft'}">Draft</button><button data-act="status" data-v="ready" aria-pressed="${E.f.status === 'ready'}">Ready</button></div>
      ${d ? `<button class="ib" data-act="dup" aria-label="Duplicate note">${ic('dup')}Duplicate</button>` : ''}
      ${d ? '<span class="sp"></span>' : ''}
      <button class="ib" data-act="menu" aria-label="More actions">${ic('more')}</button>
      ${prefillBtn()}
      <button class="pri ${dirty ? '' : 'clean'}" data-act="save" id="savebtn">${dirty ? '<span class="dirty"></span>Save' : 'Saved'}</button></div></div>`;
    }
    return `<div class="bar"><div class="bari">${prefillBtn()}${d ? '<span class="sp"></span>' : ''}
      <button class="sec" data-act="new-save" data-v="draft">Save draft</button>
      <button class="pri" data-act="new-save" data-v="ready">Save as ready</button></div></div>`;
  }
  function pop() {
    if (S.confirm === 'delete' && E) {
      const hard = !E.stored || E.stored.status === 'draft';
      return `<div class="pop" role="dialog"><div class="q">Delete “${esc(E.f.text || (E.stored && E.stored.text) || '')}”?<small>${hard ? 'The note and its audio are removed. This cannot be undone.' : 'It is ready, so it may already have been pulled: the id is kept as a tombstone, the note leaves every list.'}</small></div><div class="two"><button data-act="cancel">Cancel</button><button class="danger" data-act="del-yes">Delete</button></div></div>`;
    }
    if (S.confirm === 'rule' && G.rule) {
      return `<div class="pop" role="dialog"><div class="q">Delete “${esc(G.rule.title)}”?<small>${G.rule.usage_count ? `${G.rule.usage_count} note${G.rule.usage_count === 1 ? '' : 's'} still use it — unlink them first.` : 'The rule is removed. This cannot be undone.'}</small></div><div class="two"><button data-act="cancel">Cancel</button><button class="danger" data-act="grdel-yes" ${G.rule.usage_count ? 'disabled' : ''}>Delete</button></div></div>`;
    }
    const forceItem = '<button data-act="prefill-force">Force prefill<small>re-asks and replaces what is already filled</small></button>';
    if (S.menu === 'triage') return `<div class="pop" role="menu">${S.vp === 'phone' ? '<button data-act="t-skip">Skip<span class="sp"></span><kbd>S</kbd></button>' : ''}${forceItem}<button data-act="t-ready-here">Save &amp; mark ready<small>stays on this note</small></button><button data-act="tdup">Duplicate note</button><button data-act="t-back">Send to back<span class="sp"></span><kbd>E</kbd></button><button data-act="t-save">Save<span class="sp"></span><kbd>M</kbd></button></div>`;
    if (S.menu === 'note') return `<div class="pop" role="menu">${forceItem}<button data-act="n-ready">Save &amp; mark ready</button><button data-act="dup">Duplicate note</button><button class="danger" data-act="n-del">Delete note</button></div>`;
    return '';
  }

  /* ----------------------------------------------------- picker menus -- */
  const FDEF = {
    status: { l: 'Status', single: 1, o: [['any', 'Any'], ['draft', 'Draft'], ['ready', 'Ready']] },
    type: { l: 'Type', o: TYPES.map((t) => [t, t]) },
    pos: { l: 'Part of speech', o: POS.map((t) => [t, t]) },
    origin: { l: 'Origin', o: [['manual', 'Manual'], ['capture', 'Capture'], ['import', 'Import']] },
    audio: { l: 'Audio', single: 1, o: [['any', 'Any'], ['has', 'Has audio'], ['none', 'No audio']] },
    missing: { l: 'Missing', o: [['ipa', 'No IPA'], ['translations', 'No translation'], ['senses', 'No senses'], ['headword', 'No headword']] },
    within: { l: 'Updated', single: 1, o: [['any', 'Any time'], ['today', 'Today'], ['week', 'This week'], ['month', 'This month']] },
  };
  const SORTS = [['updated', 'Recently updated'], ['created', 'Recently created'], ['az', 'Text A–Z'], ['complete', 'Least complete first']];
  const SORT_API = { updated: 'updated_desc', created: 'created_desc', az: 'text_asc', complete: 'complete_asc' };

  function langOptions(current) {
    const out = [];
    [...(settings().default_target_langs || []), ...LANG_FALLBACK, current].forEach((l) => { if (l && !out.includes(l)) out.push(l); });
    return out.map((l) => [l, l]);
  }
  function pickDef(k) {
    if (k === 'pos') return { h: 'Part of speech', o: [['', '—'], ...POS.map((t) => [t, t]), ['__c', 'custom…']], get: () => E.f.pos, set: (v) => { if (v === '__c') { E.customPos = true; return; } setPos(v); } };
    if (k === 'type') return { h: 'Type', o: TYPES.map((t) => [t, t]), get: () => E.f.type, set: (v) => { E.f.type = v; } };
    if (k.startsWith('trl:')) {
      const i = +k.slice(4);
      return { h: 'Language', o: langOptions(E.f.translations[i] && E.f.translations[i].lang), get: () => E.f.translations[i].lang, set: (v) => { E.f.translations[i].lang = v; } };
    }
    if (k === 'rule') return { h: 'Grammar rule', o: [['', 'No rule linked'], ...(S.rules || []).map((r) => [String(r.id), r.title])], get: () => (E.f.grammar_rule_id == null ? '' : String(E.f.grammar_rule_id)), set: (v) => { E.f.grammar_rule_id = v ? Number(v) : null; if (v && S.vp === 'phone' && S.tab === 'meaning') S.tab = 'grammar'; } };
    if (k === 'queue') {
      const o = T.queues.map((q) => [q.id, `${queueLabel(q)}${T.counts[q.id] !== undefined ? ` · ${T.counts[q.id]}` : ''}`]);
      if (T.adhoc) o.push(['__adhoc', `${queueLabel(T.adhoc)} · unsaved`]);
      return {
        h: 'Queue', o, acts: [['__edit', 'Edit queue…'], ['__savenew', 'Save as new queue…']],
        get: () => (T.adhoc ? '__adhoc' : T.selectedId),
        set: (v) => {
          if (v === '__edit') { openQueueEditor(false); return; }
          if (v === '__savenew') { openQueueEditor(true); return; }
          if (v === '__adhoc') return;
          T.adhoc = null; T.selectedId = v;
          try { localStorage.setItem('stabbur_triage_queue_id', v); } catch { /* ignore */ }
          loadQueue().then(() => toast(`Queue: ${queueLabel(activeQueue())}`));
        },
      };
    }
    if (k === 'sort') return { h: 'Sort by', o: SORTS, get: () => N.sort, set: (v) => { N.sort = v; N.offset = 0; fetchNotes(); } };
    if (k.startsWith('f:')) {
      const f = k.slice(2); const D = FDEF[f];
      return { h: D.l, o: D.o, multi: !D.single, get: () => N.F[f], set: (v) => { fToggle(f, v); N.offset = 0; fetchNotes(); } };
    }
    return null;
  }
  function menuHtml() {
    if (!S.pick) return '';
    const D = pickDef(S.pick.k);
    if (!D) return '';
    const val = D.get();
    const on = (v) => (D.multi ? val.includes(v) : val === v);
    return `<div class="menu ${S.pick.up ? 'up' : ''}" role="listbox" style="left:${S.pick.x}px;top:${S.pick.y}px">${D.h ? `<div class="mh">${D.h}</div>` : ''}${D.o.map(([v, l]) => `<button class="mi" role="option" data-act="pickv" data-v="${esc(v)}" aria-checked="${on(v)}"><span class="ck">${on(v) ? ic('check', 's') : ''}</span>${esc(l)}</button>`).join('')}${D.acts ? `<div class="sep"></div>${D.acts.map(([v, l]) => `<button class="mi act" data-act="pickv" data-v="${esc(v)}"><span class="ck"></span>${esc(l)}</button>`).join('')}` : ''}</div>`;
  }
  const scroller = () => app.querySelector('.scroll');
  function openPick(btn) {
    const r = btn.getBoundingClientRect(); const d = app.getBoundingClientRect();
    const x = Math.max(8, Math.min(r.left - d.left, d.width - 232));
    const below = d.bottom - r.bottom; const up = below < 260 && (r.top - d.top) > below;
    // `sc` is what tells a real scroll apart from a re-render's restore of
    // the position the page already had (design D1).
    const sc = scroller();
    S.pick = { k: btn.dataset.pick, x, y: up ? r.top - d.top - 4 : r.bottom - d.top + 4, up, sc: sc ? sc.scrollTop : 0 };
  }

  /* ------------------------------------------------------------ sheets -- */
  function sheetShell(label, title, inner, foot = '', extra = '') {
    const a = S.sheet.anim ? 'anim' : '';
    return `<div class="sheetwrap ${a}"><div class="scrim" data-act="close"></div><div class="sheet" role="dialog" aria-label="${esc(label)}">
      <div class="grab"></div><div class="sh"><h3>${title}</h3><span class="sp"></span><button class="ib" data-act="close" aria-label="Close">${ic('x')}</button></div>${inner}${foot}${extra}</div></div>`;
  }
  function sheet() {
    if (!S.sheet) return '';
    const k = S.sheet.kind;
    if (k === 'filters') return filterSheet();
    if (k === 'queue') return queueSheet();
    if (k === 'merge' && S.sheet.src === 'group') return mergeSheet();
    if (!E) return '';
    if (k === 'similar') return simSheet();
    if (k === 'merge') return mergeSheet();
    if (k === 'dups') return E.dup.length ? dupsSheet() : '';
    if (k === 'definitions') return sensesSheet();
    return suggestSheet(k);
  }
  function used(k, c) {
    const f = E.f;
    if (k === 'translations') return f.translations.some((t) => t.text === c.v && t.lang === c.lang);
    if (k === 'pos') return !!c.v && f.pos === c.v;
    if (k === 'ipa') return c.asm ? f.transcription.trim() === c.v : ` ${f.transcription.trim()} `.includes(` ${c.v} `);
    if (k === 'inflections') {
      const keys = shapeKeys(f.pos).filter((x) => x in c.v);
      return keys.length > 0 && keys.every((x) => (f.inflections[x] || '') === normalizeInflectionValue(x, c.v[x]));
    }
    if (k === 'stt') return f.text.trim() === c.v;
    if (k === 'audio') return !!E.usedSha && E.usedSha === c.sha && f.audio_blob === E.usedBlob;
    return false;
  }
  function candRow(k, p, c, i) {
    if (c.gap) return `<div class="none">No entry for “${esc(c.token)}”</div>`;
    const u = used(k, c);
    const pm = (E.f.pos && c.tag && c.tag === normalizePosTag(E.f.pos) && (k === 'translations' || k === 'audio')) ? `<span class="pm" title="matches ${esc(E.f.pos)}">${esc(POSAB[E.f.pos] || E.f.pos)}</span>` : '';
    const busy = S.sheet.busy === `${p}:${i}`;
    const confirmStt = k === 'stt' && S.sheet.confirmStt === `${p}:${i}`;
    let label = u ? 'Used' : (k === 'ipa' && c.asm ? 'Replace' : 'Use');
    if (busy) label = '…';
    if (confirmStt) label = 'Replace?';
    const disabled = (k === 'pos' && !c.v) || busy;
    const btn = (k === 'pos' && !c.v) ? '' : `<button class="use ${u ? 'done' : ''}" data-act="use" data-p="${esc(p)}" data-i="${i}" ${disabled ? 'disabled' : ''}>${label}</button>`;
    if (k === 'inflections') {
      const order = shapeKeys(c.pos);
      const entries = Object.entries(c.v).sort((a, b) => {
        const ia = order.indexOf(a[0]); const ib = order.indexOf(b[0]);
        return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib);
      });
      return `<div class="cd inf"><div class="v"><table class="mt">${entries.map(([a, b]) => `<tr><th>${esc(shapeLabel(a))}</th><td>${esc(b)}</td></tr>`).join('')}</table>${c.ctx ? `<small>${esc(c.ctx)}</small>` : ''}</div>${btn}</div>`;
    }
    if (k === 'audio') {
      const key = `cand:${c.sha}`;
      const dur = c.sha ? durationOf(previewUrl(c.sha)) : null;
      return `<div class="cd"><button class="pl" data-act="cplay" data-key="${esc(key)}" data-url="${esc(previewUrl(c.sha))}" aria-label="Play">${ic(S.playKey === key ? 'pause' : 'play')}</button><div class="v"><b>${esc(c.v || p)}</b>${pm}${c.ctx ? `<small>${esc(c.ctx)}</small>` : ''}<small>${dur ? `${dur.toFixed(2)} s` : (dur === 0 ? '—' : '… s')}</small></div>${btn}</div>`;
    }
    const v = k === 'ipa' ? `<b class="ipa">${esc(c.v)}</b>` : `<b>${esc(c.v || c.raw || '')}</b>`;
    const lead = k === 'translations' ? `<span class="lg">${esc(c.lang)}</span>` : '';
    return `<div class="cd ${c.asm ? 'asm' : ''}">${lead}<div class="v">${v}${pm}${c.ctx ? `<small>${esc(c.ctx)}</small>` : ''}</div>${btn}</div>`;
  }
  function orderedList(k, list) {
    // One box per provider covers several languages now, so rows are
    // grouped by language in the operator's own target-language order and
    // each group is ordered by part of speech — the box reads top to
    // bottom the way the Translations field does.
    if (k === 'translations') {
      const langs = targetLangs();
      const grouped = langs.flatMap((l) => orderByPos(list.filter((c) => c.lang === l), E.f.pos));
      const rest = list.filter((c) => !langs.includes(c.lang));
      return grouped.concat(rest);
    }
    if (k === 'audio') return orderByPos(list, E.f.pos);
    if (k === 'pos' && E.f.pos) {
      const m = list.filter((c) => c.v === E.f.pos);
      return m.length ? m.concat(list.filter((c) => c.v !== E.f.pos)) : list.slice();
    }
    return list;
  }
  // One provider's box. For translations it LISTS every target language
  // that provider is enabled for (operator, 2026-11-23: one box per
  // provider, languages inside it — superseding stabbur-editor-fixes D4's
  // per-language grouping in the SHEET; Settings keeps its per-language
  // lists). Narrowing what is listed never changes what was asked or the
  // indices the Use buttons carry — `data-i` always indexes the provider's
  // own answer.
  function provBox(k, p, pi, st, q) {
    const R = st.P[p] || { loading: true, list: [] };
    const over = st.pq[p] !== undefined && st.pq[p].trim() && st.pq[p].trim() !== q.trim();
    const pqv = over ? st.pq[p].trim() : q;
    const cnt = null;
    const cOver = false;
    const all = R.list || [];
    const langs = k === 'translations' ? langsFor(p) : null;
    const list = langs ? all.filter((c) => langs.includes(c.lang)) : all;
    const n = list.filter((c) => !c.gap).length;
    let body = `<div class="prv"><div class="prvh"><span class="n">${pi + 1}</span>${esc(p)}
        ${langs && langs.length ? `<span class="lgs">${langs.map((l) => `<span class="lg">${esc(l)}</span>`).join('')}</span>` : ''}
        ${k === 'stt' ? '' : `<button class="pqb ${over || cOver ? 'over' : ''}" data-act="pqedit" data-p="${esc(p)}" title="Query${cnt === null ? '' : ' and count'} for ${esc(p)} only">${over ? `“${esc(pqv)}”` : `${ic('pen', 's')} query`}${cOver ? ` <span class="cnt">· ${cnt}</span>` : ''}</button>`}
        <span class="sp"></span><span class="c">${R.loading ? '…' : `${n || 'no'} result${n === 1 ? '' : 's'}`}</span></div>`;
    if (st.pqOpen[p]) {
      const stepper = cnt === null ? '' : `<div class="stepper ${cOver ? 'over' : ''}" title="Sentences from ${esc(p)} — this note only"><button data-act="pc" data-p="${esc(p)}" data-v="-1" aria-label="Fewer from ${esc(p)}" ${cnt <= 1 ? 'disabled' : ''}>−</button><span>${cnt}</span><button data-act="pc" data-p="${esc(p)}" data-v="1" aria-label="More from ${esc(p)}" ${cnt >= 10 ? 'disabled' : ''}>+</button></div>`;
      body += `<div class="pqrow"><input class="in" data-f="pq" data-p="${esc(p)}" value="${esc(st.pq[p] !== undefined ? st.pq[p] : '')}" aria-label="Query for ${esc(p)}" spellcheck="false" placeholder="${esc(q)}">${stepper}<button class="ib" data-act="pqreset" data-p="${esc(p)}" title="Back to the shared query${cnt === null ? '' : ' and count'}">Reset</button><button class="ib ${R.loading && S.sheet.pspin === p ? 'spin' : ''}" data-act="prerun" data-p="${esc(p)}" aria-label="Run ${esc(p)} again">${ic('rerun')}</button></div>`;
    }
    // A per-language failure is named with its language, because one box
    // now covers several and "Lookup failed" alone would not say which.
    const langErr = langs && R.errs
      ? langs.filter((l) => R.errs[l]).map((l) => `${l}: ${R.errs[l]}`).join(' · ')
      : null;
    if (R.loading) body += '<div class="skel"></div>';
    else if (R.error || langErr) body += `<div class="err">${esc(R.error || langErr)}</div>`;
    else if (R.note) body += `<div class="none">${esc(R.note)}</div>`;
    else if (!n && !list.length) body += `<div class="none">Nothing for “${esc(R.query !== undefined ? R.query : pqv)}”</div>`;
    if (!R.loading) orderedList(k, list).forEach((c) => { body += candRow(k, p, c, all.indexOf(c)); });
    return `${body}</div>`;
  }
  function suggestSheet(k) {
    const st = E.cands[k] || { q: defaultQuery(k), pq: {}, pc: {}, pqOpen: {}, P: {} };
    const q = st.q;
    const { off, links } = kindProviders(k);
    const enabled = enabledFor(k);
    let body = '';
    if (!enabled.length) body += `<div class="none" style="margin-top:14px">No providers answer ${esc(KINDS[k].toLowerCase())} right now${k === 'stt' ? '' : ' — check Settings → Provider order, or whether smia is reachable'}.</div>`;
    // Every kind, translations included, is one box per provider. A
    // translations box names the languages it answers for.
    enabled.forEach((p, pi) => { body += provBox(k, p, pi, st, q); });
    if (k === 'translations') {
      const bare = targetLangs().filter((lang) => !kindProviders('translations', lang).enabled.length);
      if (bare.length) body += `<div class="none">No provider is enabled for ${bare.map(esc).join(', ')} — Settings → Provider order.</div>`;
    }
    if (k === 'audio') {
      body += reuseBox();
      if (links.length) {
        body += `<div class="ext"><span class="t">Open elsewhere</span>${links.map((p) => {
          const R = st.P[p];
          const url = (R && R.url) || (p === 'forvo' ? `https://forvo.com/search/${encodeURIComponent(q)}/no/` : `https://filmot.com/search/${encodeURIComponent(q)}/1?lang=no`);
          return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(p)}<span class="sp"></span>${ic('ext')}</a>`;
        }).join('')}</div>`;
      }
      body += audioActions();
    }
    // One box per provider, so the count is providers switched off for
    // EVERY target language — summing per-language would count the same
    // provider once per language it is off for.
    const offCount = k === 'translations'
      ? [...new Set(targetLangs().flatMap((lang) => ((settings().providers || {})[trKey(lang)] || {}).order || []))]
        .filter((pr) => !enabled.includes(pr)).length
      : off;
    body += `<div class="shf">Order follows Settings · <button data-act="go" data-v="settings">Provider order</button>${offCount ? ` · ${offCount} switched off` : ''}</div>`;
    const spinning = S.sheet.spin && enabled.some((p) => st.P[p] && st.P[p].loading);
    return sheetShell(`${KINDS[k]} suggestions`, KINDS[k], `<div class="shq"><input class="in" id="shq" data-f="q" value="${esc(q)}" aria-label="Shared query" spellcheck="false" ${k === 'stt' ? 'readonly' : ''}><button class="ib ${spinning ? 'spin' : ''}" data-act="rerun" aria-label="Run all providers again">${ic('rerun')}</button></div><div class="shb">${body}</div>`);
  }
  // stabbur-triage-queues D9: a recording already stored on another note can
  // be attached to this one — found through the notes that reference it.
  function reuseBox() {
    const R = S.sheet.reuse || { q: '', rows: null };
    let rows = '';
    if (R.loading) rows = '<div class="skel"></div>';
    else if (R.rows && !R.rows.length) rows = `<div class="none">No note with a recording matches “${esc(R.q)}”</div>`;
    else if (R.rows) {
      rows = R.rows.map((n) => {
        const key = `reuse:${n.id}`;
        const tr = glossOf(n);
        return `<div class="cd"><button class="pl" data-act="cplay" data-key="${esc(key)}" data-url="${esc(blobUrl(n.audio_blob))}" aria-label="Play">${ic(S.playKey === key ? 'pause' : 'play')}</button><div class="v"><b>${esc(n.text)}</b><small>${esc([n.status, n.origin, tr].filter(Boolean).join(' · '))}</small></div><button class="use" data-act="rattach" data-v="${esc(n.id)}">${E.f.audio_blob === n.audio_blob ? 'Used' : 'Attach'}</button></div>`;
      }).join('');
    }
    return `<div class="reuse"><span class="t">Reuse from another note</span><div class="srch"><label class="box">${ic('search')}<input class="in" data-f="reuseq" placeholder="Text, headword or translation" value="${esc(R.q)}" aria-label="Search your notes' audio"></label><button class="btn-s" data-act="rsearch">Search</button></div>${rows}</div>`;
  }

  /* --------------------------------------------------- similar / merge -- */
  // stabbur-senses-model: `headword` replaced `lemma`; senses (`sn`) and the
  // Unsorted tray (`ux`) replaced examples — both ADD on the server.
  const TAKES = [['text', 'Text'], ['headword', 'Headword'], ['pos', 'Part of speech'], ['infl', 'Inflections'], ['audio', 'Audio'], ['ipa', 'IPA'], ['tr', 'Translations'], ['sn', 'Senses'], ['ux', 'Unsorted examples']];
  const TAKE_FIELDS = { text: ['text'], headword: ['headword'], pos: ['pos'], infl: ['inflections'], audio: ['audio_blob', 'audio_sel_ms'], ipa: ['transcription'], tr: ['translations'], sn: ['senses'], ux: ['unsorted_examples'] };
  function valsOfMatch(m) {
    return { text: m.text || '', headword: m.headword || '', pos: m.pos || '', infl: m.inflections || {}, audio: m.audio_blob || null, ipa: m.transcription || '', tr: m.translations || [], sn: m.senses || [], ux: m.unsorted_examples || [] };
  }
  function valsOfForm() {
    const p = payload(E.f, false);
    return { text: p.text, headword: p.headword || '', pos: p.pos || '', infl: p.inflections || {}, audio: p.audio_blob, ipa: p.transcription || '', tr: p.translations, sn: p.senses, ux: p.unsorted_examples };
  }
  const senseLine = (x) => Object.values(x.definition || {}).join(' · ');
  function tval(o, k) {
    if (k === 'tr') return o.tr.map((t) => `${t.lang} ${t.text}`).join(', ');
    if (k === 'sn') return o.sn.map((x, i) => `${i + 1}. ${senseLine(x)}${x.examples && x.examples.length ? ` (+${x.examples.length})` : ''}`).join('  ');
    if (k === 'ux') return o.ux.map((x) => x.nb).join(' · ');
    if (k === 'infl') return Object.values(o.infl).filter(Boolean).join(' · ');
    if (k === 'audio') {
      if (!o.audio) return '';
      const d = durationOf(blobUrl(o.audio));
      return `recording${d ? ` · ${d.toFixed(2)} s` : ''}`;
    }
    if (k === 'ipa') return o.ipa ? `/${o.ipa}/` : '';
    return o[k] || '';
  }
  // stabbur-small-fixes D2 — the server's join rule (routes/notes.py
  // `_join_take_value`), mirrored only so a take row can preview the value
  // the survivor will hold. The server applies it; this never does.
  const joinKey = (s) => s.split(/\s+/).filter(Boolean).join(' ').toLowerCase();
  const joinParts = (s) => s.split('/').filter((x) => x.trim()).map(joinKey);
  function joinTake(kept, taken) {
    const a = kept == null ? '' : String(kept); const b = taken == null ? '' : String(taken);
    if (!a.trim()) return b;
    if (!b.trim()) return a;
    if (joinParts(b).includes(joinKey(a)) || joinParts(a).includes(joinKey(b))) return a;
    return `${a.trim()} / ${b.trim()}`;
  }
  function joinInfl(kept, taken) {
    const out = {};
    [...Object.keys(kept || {}), ...Object.keys(taken || {}).filter((k) => !(k in (kept || {})))].forEach((k) => { out[k] = joinTake((kept || {})[k], (taken || {})[k]); });
    return out;
  }
  // A take row's preview: what the survivor will HOLD after the take — the
  // joined result for text and inflections, the source's value otherwise.
  function takePreview(md, k) {
    if (!tval(md.fromVals, k)) return '';
    if (k === 'text') return joinTake(md.keepVals.text, md.fromVals.text);
    if (k === 'infl') return tval({ infl: joinInfl(md.keepVals.infl, md.fromVals.infl) }, 'infl');
    return tval(md.fromVals, k);
  }
  const openIsReady = () => (E.stored && E.stored.status === 'ready') || (E.ctx === 'note' && E.f.status === 'ready');
  // The take toggles' starting state: a field is pre-taken when the other
  // note has it and the survivor does not (lists: whenever they differ).
  function takeDefaults(keep, from) {
    const t = {};
    TAKES.forEach(([k]) => {
      const mine = tval(keep, k); const theirs = tval(from, k);
      t[k] = !!theirs && (!mine || k === 'tr' || k === 'sn' || k === 'ux') && mine !== theirs;
    });
    return t;
  }
  function retake(sh) {
    const md = mergeModel(sh);
    sh.take = md ? takeDefaults(md.keepVals, md.fromVals) : {};
    sh.confirm = false;
  }
  function preTake() { retake(S.sheet); }
  function defaultDir(m) {
    if (m.status !== 'draft' && !openIsReady()) return 'out';
    return 'in';
  }
  // A stored draft whose form says Ready (unsaved) cannot be merged away —
  // the server refuses a draft submitted as ready — and is not a ready note
  // to refill either. The one direction that stays blocked.
  const mergeOutBlocked = () => !!E && E.ctx === 'note' && !!E.stored && E.stored.status === 'draft' && E.f.status === 'ready';

  /* ------------------------------------------- merge model + refill -- */
  // stabbur-duplicates: ONE view of a pending merge, whichever sheet holds
  // it — the similar sheet's accordion (`kind: 'similar'`: the open match +
  // a direction) or the merge sheet opened from the identical-note banner
  // (`src: 'editor'`) or a Duplicates group (`src: 'group'`), both keyed by
  // keep/away ids. The open note is read from the form, every other note
  // from the row the server sent.
  // Status AND type are the stored ones: the server checks the refill
  // draft against the stored type, so the picker must list that type even
  // when the form's type picker has been changed without saving.
  const openInfo = () => ({ id: E.id, text: E.f.text, status: E.stored ? E.stored.status : 'draft', type: E.stored ? E.stored.type : E.f.type, source_lang: E.stored ? E.stored.source_lang : E.f.source_lang, pos: E.f.pos });
  function mergeModel(sh) {
    if (!sh) return null;
    let keepId; let awayId; let other = null;
    if (sh.kind === 'similar') {
      if (!E) return null;
      other = E.sim.find((x) => x.id === sh.open);
      if (!other) return null;
      const into = sh.dir !== 'out';
      keepId = into ? E.id : other.id; awayId = into ? other.id : E.id;
    } else if (sh.kind === 'merge') {
      keepId = sh.keep; awayId = sh.away;
    } else return null;
    const isOpen = (id) => sh.src !== 'group' && !!E && id === E.id;
    const info = (id) => (isOpen(id) ? openInfo() : (other && other.id === id ? other : sh.notes[id]));
    const vals = (id) => (isOpen(id) ? valsOfForm() : valsOfMatch(info(id)));
    const keep = info(keepId); const away = info(awayId);
    if (!keep || !away) return null;
    return {
      keepId, awayId, keep, away, keepVals: vals(keepId), fromVals: vals(awayId),
      // Stored status decides: a ready note is never deleted, only refilled
      // (design D2) — whatever an unsaved toggle on the form says.
      awayReady: away.status === 'ready',
      participants: sh.kind === 'similar' ? [E.id, other.id] : sh.ids,
    };
  }
  // The refill picker's data: same-type drafts (server-searched), and how
  // many drafts of other types the hint says are hidden.
  function ensureRefill() {
    const sh = S.sheet;
    if (!sh || sh.busy) return;
    const md = mergeModel(sh);
    if (!md || !md.awayReady) return;
    const lang = md.away.source_lang || 'no';
    if (sh.rf && sh.rf.awayId === md.awayId && sh.rf.type === md.away.type && sh.rf.lang === lang) return;
    // Same type AND same language: the server refuses a refill draft that
    // differs in either, so the picker never offers one.
    sh.rf = { awayId: md.awayId, type: md.away.type, lang, q: '', rows: null, baseRows: [], sameTotal: 0, other: 0, draft: null, seq: 0 };
    fetchRefill(sh.rf, true);
  }
  let rfTimer;
  async function fetchRefill(rf, first) {
    const seq = ++rf.seq;
    const [r, all] = await Promise.all([
      api(`/api/notes/authoring${qs({ status: 'draft', type: rf.type, source_lang: rf.lang, q: rf.q.trim(), sort: 'updated_desc', limit: 200 })}`),
      first ? api(`/api/notes/authoring${qs({ status: 'draft', source_lang: rf.lang, limit: 1 })}`) : null,
    ]);
    if (seq !== rf.seq) return;
    rf.rows = r.status === 200 ? r.body.notes || [] : [];
    if (first) {
      rf.baseRows = rf.rows;
      rf.sameTotal = r.status === 200 ? r.body.total || 0 : 0;
      rf.other = all && all.status === 200 ? Math.max(0, (all.body.total || 0) - rf.sameTotal) : 0;
    }
    scheduleRender();
  }
  function refillAny(sh, md) {
    const rf = sh.rf;
    if (!rf || rf.rows === null) return true; // still loading: not "none"
    return rf.baseRows.some((o) => !md.participants.includes(o.id)) || rf.sameTotal > rf.baseRows.length;
  }
  function refillStep(sh, md) {
    const rf = sh.rf; const away = md.away;
    let rows;
    if (!rf || rf.rows === null) rows = '<div class="rfhint">Loading drafts…</div>';
    else if (!refillAny(sh, md)) {
      rows = `<div class="rfempty"><b>No ${esc(away.type)} drafts to refill with.</b><small>${qt(away.text)} is ready, so it can only leave by being refilled — and there is no ${esc(away.type)} draft to refill it from. Capture or create one first, or keep both notes as they are.</small></div>`;
    } else {
      const list = rf.rows.filter((o) => !md.participants.includes(o.id));
      rows = `<div class="srch" style="padding-top:2px"><label class="box">${ic('search')}<input class="in" data-f="rq" placeholder="Search ${esc(away.type)} drafts" aria-label="Search ${esc(away.type)} drafts" value="${esc(rf.q)}"></label></div>
        <div class="rfhint">Only ${esc(away.type)} drafts are shown — ${qt(away.text)} is a ${esc(away.type)}.${rf.other ? ` ${rf.other} draft${rf.other === 1 ? '' : 's'} of other types hidden.` : ''}</div>
        <div class="rfl">${list.map((o) => {
    const on = !!rf.draft && rf.draft.id === o.id;
    const tr = glossOf(o) || 'no translation';
    return `<div class="cd rf ${on ? 'sel' : ''}" data-act="pickdraft" data-v="${esc(o.id)}"><div class="v"><b>${esc(o.text)}</b><small>${esc([o.pos || '—', tr].join(' · '))}</small></div><span class="ad ${o.audio_blob ? '' : 'off'}" title="${o.audio_blob ? 'has audio' : 'no audio'}">${ic('snd')}</span><button class="use ${on ? 'done' : ''}" data-act="pickdraft" data-v="${esc(o.id)}">${on ? `${ic('check', 's')} Picked` : 'Pick'}</button></div>`;
  }).join('') || `<div class="none">No ${esc(away.type)} draft matches “${esc(rf.q)}”</div>`}</div>`;
    }
    const C = rf && rf.draft;
    return `<div class="mstep warn"><span class="n">3</span>Refill ${qt(away.text)}</div>
      <div class="rfwhy"><b>${qt(away.text)}</b> can't be deleted — it may already be a card on your phone. Refill it with a draft instead:</div>
      ${rows}
      ${C ? `<div class="rfsum">
        <div>${ic('rerun')}<span><b>${qt(away.text)}</b> (ready) will be rewritten with everything from draft <b>${qt(C.text)}</b></span></div>
        <div>${ic('trash')}<span>draft <b>${qt(C.text)}</b> is deleted</span></div>
        <div>${ic('phone')}<span>card progress on the phone is kept but shows the new content</span></div></div>` : ''}`;
  }
  function commitInfo(sh, md) {
    const tk = sh.take || {};
    const chosen = TAKES.filter(([k]) => tk[k] && tval(md.fromVals, k));
    const cnt = chosen.length;
    const fields = `${cnt} field${cnt === 1 ? '' : 's'}`;
    const C = md.awayReady && sh.rf ? sh.rf.draft : null;
    const label = md.awayReady
      ? `Merge “${esc(md.away.text)}” into “${esc(md.keep.text)}”`
      : `Merge ${fields} · keep “${esc(md.keep.text)}”`;
    const disabled = md.awayReady && !C;
    let why = '';
    if (disabled) why = refillAny(sh, md) ? `Pick a draft to refill ${qt(md.away.text)} first.` : `Nothing to refill ${qt(md.away.text)} with — the merge can't run.`;
    return { cnt, chosen, label, disabled, why, C };
  }
  function confirmHtml(sh, md) {
    const ci = commitInfo(sh, md);
    if (!sh.confirm || !ci.C) return '';
    return `<div class="cfw"><div class="cf" role="alertdialog" aria-label="Merge and refill?"><h4>Merge and refill?</h4><ol>
      <li><b>${qt(md.keep.text)}</b> takes ${ci.cnt} field${ci.cnt === 1 ? '' : 's'} from ${qt(md.away.text)} — ${esc(ci.chosen.map(([, l]) => l.toLowerCase()).join(', ') || 'nothing')}.</li>
      <li><b>${qt(md.away.text)}</b> (ready) is rewritten with everything from draft <b>${qt(ci.C.text)}</b>. It keeps its id, so card progress on the phone is kept but shows the new content.</li>
      <li>Draft <b>${qt(ci.C.text)}</b> is deleted. This cannot be undone.</li></ol>
      <div class="two"><button data-act="cfno">Cancel</button><button class="go" data-act="cfyes">Merge &amp; refill</button></div></div></div>`;
  }
  function takesHtml(sh, md, key) {
    const tk = sh.take || {}; const from = md.fromVals;
    return `<div class="takes">${TAKES.map(([k, l]) => {
      const v = takePreview(md, k); const on = !!tk[k] && !!v;
      return `<div class="take ${v ? '' : 'dis'}"><span class="k">${l}</span>${k === 'audio' && v ? `<button class="pl" data-act="cplay" data-key="${key}" data-url="${esc(blobUrl(from.audio))}" aria-label="Play ${esc(from.text)} audio">${ic(S.playKey === key ? 'pause' : 'play')}</button>` : ''}<span class="v ${k === 'ipa' ? 'ipa' : ''}" ${v ? `data-act="take" data-v="${k}"` : ''}>${v ? esc(v) : '<span style="color:var(--faint)">empty</span>'}</span><button class="tg" ${v ? `data-act="take" data-v="${k}"` : 'disabled'} aria-pressed="${on}" aria-label="Take ${l}"></button></div>`;
    }).join('')}</div>`;
  }

  function simSheet() {
    const sh = S.sheet;
    let extra = '';
    const body = E.sim.map((o) => {
      const open = sh.open === o.id;
      let html = `<div class="sim"><div class="simt"><b>${esc(o.text)}</b><small><span class="st ${o.status}">${o.status}</span> · ${esc(o.type)}${o.pos ? ` · ${esc(o.pos)}` : ''}</small></div>
        <div class="sima">${E.ctx === 'triage' ? `<a class="lnk" href="#/notes/${esc(o.id)}" target="_blank" rel="noopener">${ic('ext')} Open</a>` : `<button class="lnk" data-act="simopen" data-v="${esc(o.id)}">${ic('ext')} Open</button>`}<button class="lnk" data-act="mergeopen" data-v="${esc(o.id)}" aria-expanded="${open}">${ic('merge')} ${open ? 'Hide merge' : 'Merge…'}</button></div>`;
      if (open) {
        const md = mergeModel(sh);
        const into = sh.dir !== 'out';
        // stabbur-duplicates: a ready note is no longer a dead end in either
        // direction — merged away, it is refilled (step 3), never deleted.
        const outBlocked = mergeOutBlocked();
        const blocked = !into && outBlocked;
        const ci = commitInfo(sh, md);
        html += `<div class="dir" role="group" aria-label="Merge direction"><button data-act="mdir" data-v="in" aria-pressed="${into}">Into this note</button><button data-act="mdir" data-v="out" aria-pressed="${!into}" ${outBlocked ? 'disabled title="Only a draft can be merged away — this note is ready"' : ''}>This note into “${esc(o.text)}”</button></div>
          ${outBlocked ? '<div class="dirwhy">Only a draft can be merged away — this note is ready, so it can only absorb.</div>' : ''}
          <div class="dirnote"><b>${esc(md.keep.text)}</b> survives. Take from <b>${esc(md.away.text)}</b>${into ? '' : ' (this note)'}, which is then ${md.awayReady ? 'refilled' : 'deleted'}.</div>
          ${takesHtml(sh, md, `take:${o.id}`)}
          ${md.awayReady ? refillStep(sh, md) : ''}
          ${ci.why && !blocked ? `<div class="mwhy">${ci.why}</div>` : ''}
          <button class="pri mergebtn" data-act="merge" data-v="${esc(o.id)}" ${blocked || ci.disabled || sh.busy ? 'disabled' : ''}>${sh.busy ? 'Merging…' : ci.label}</button>`;
        extra = confirmHtml(sh, md);
      }
      return `${html}</div>`;
    }).join('');
    return sheetShell('Similar notes', 'Similar notes', `<div class="shb">${body || '<div class="none">No similar notes</div>'}<div class="shf">Text and inflections are joined with “ / ” (inflections slot by slot). Translations, senses and unsorted examples are added. IPA, audio, headword and part of speech replace the survivor's value.</div></div>`, '', extra);
  }

  // The merge sheet the identical-note banner (src 'editor') and a
  // Duplicates group (src 'group', design D3: pick a survivor, then merge
  // the others in one at a time) open — mockups/stabbur-duplicates.html.
  function mergeSheet() {
    const sh = S.sheet; const md = mergeModel(sh);
    if (!md) return '';
    const editorSrc = sh.src === 'editor';
    const lbl = (id) => { const n = editorSrc && id === E.id ? openInfo() : sh.notes[id]; return `${esc(n.text)}<small>${n.status}</small>`; };
    let dir; let head;
    if (editorSrc) {
      const other = sh.notes[sh.other];
      const outBlocked = mergeOutBlocked();
      dir = `<div class="dir" role="group" aria-label="Merge direction"><button data-act="mkeep" data-v="${esc(E.id)}" aria-pressed="${sh.keep === E.id}">Into this note</button><button data-act="mkeep" data-v="${esc(other.id)}" aria-pressed="${sh.keep === other.id}" ${outBlocked ? 'disabled title="Only a draft can be merged away — this note is ready"' : ''}>This note into “${esc(other.text)}”</button></div>
        ${outBlocked ? '<div class="dirwhy">Only a draft can be merged away — this note is ready, so it can only absorb.</div>' : ''}`;
      head = `<div class="sim" style="border:0;padding-bottom:0"><div class="simt"><b>${esc(other.text)}</b><small><span class="st ${other.status}">${other.status}</span> · ${esc(other.type)}${other.pos ? ` · ${esc(other.pos)}` : ''}</small></div></div>`;
    } else {
      dir = `<div class="dir" role="group" aria-label="Keep">${sh.ids.map((id) => `<button data-act="mkeep" data-v="${esc(id)}" aria-pressed="${sh.keep === id}">${lbl(id)}</button>`).join('')}</div>`;
      if (sh.ids.length > 2) dir += `<div class="dirnote" style="padding-top:12px">Merge away — one at a time, the group shrinks with each merge</div><div class="dir" role="group" aria-label="Merge away" style="margin-top:4px">${sh.ids.filter((id) => id !== sh.keep).map((id) => `<button data-act="maway" data-v="${esc(id)}" aria-pressed="${sh.away === id}">${lbl(id)}</button>`).join('')}</div>`;
      head = `<div class="sim" style="border:0;padding-bottom:0"><div class="simt"><b>${esc(sh.key)}</b><small>${esc(sh.type)} · ${sh.ids.length} identical notes</small></div></div>`;
    }
    const ci = commitInfo(sh, md);
    const inner = `<div class="shb">${head}
      <div class="mstep"><span class="n">1</span>${editorSrc ? 'Direction' : 'Keep — the survivor'}</div>${dir}
      <div class="dirnote"><b>${esc(md.keep.text)}</b> survives. Take from <b>${esc(md.away.text)}</b>, which is then ${md.awayReady ? 'refilled' : 'deleted'}.</div>
      <div class="mstep"><span class="n">2</span>Take from ${qt(md.away.text)}</div>${takesHtml(sh, md, `take:${md.awayId}`)}
      <div class="shf" style="padding-top:8px">Text and inflections are joined with “ / ” (inflections slot by slot). Translations, senses and unsorted examples are added. IPA, audio, headword and part of speech replace the survivor's value.</div>
      ${md.awayReady ? refillStep(sh, md) : ''}</div>`;
    const foot = `<div class="shfoot col">${ci.why ? `<div class="why">${ci.why}</div>` : ''}<button class="pri" data-act="mcommit" ${ci.disabled || sh.busy ? 'disabled' : ''}>${sh.busy ? 'Merging…' : ci.label}</button></div>`;
    return sheetShell('Merge', editorSrc ? 'Similar notes · merge' : 'Merge duplicates', inner, foot, confirmHtml(sh, md));
  }
  const pickAway = (sh, keep) => sh.ids.find((id) => id !== keep && sh.notes[id] && sh.notes[id].status === 'draft') || sh.ids.find((id) => id !== keep);

  /* ----------------------------------------------- notes list + filters -- */
  function fToggle(f, v) {
    const D = FDEF[f];
    if (D.single) N.F[f] = (N.F[f] === v && v !== 'any') ? 'any' : v;
    else { const a = N.F[f]; const i = a.indexOf(v); if (i < 0) a.push(v); else a.splice(i, 1); }
  }
  function activeChips() {
    const out = [];
    Object.keys(FDEF).forEach((f) => {
      const D = FDEF[f];
      if (D.single) { if (N.F[f] !== 'any') out.push([f, N.F[f], D.o.find((o) => o[0] === N.F[f])[1].toLowerCase()]); } else N.F[f].forEach((v) => out.push([f, v, D.o.find((o) => o[0] === v)[1].toLowerCase()]));
    });
    return out;
  }
  function notesFilterParams() {
    const F = N.F; const p = {};
    if (F.status !== 'any') p.status = F.status;
    if (F.type.length) p.type = F.type.join(',');
    if (F.pos.length) p.pos = F.pos.join(',');
    if (F.origin.length) p.origin = F.origin.join(',');
    if (F.audio !== 'any') p.audio = F.audio;
    if (F.missing.length) p.missing = F.missing.join(',');
    if (F.within !== 'any') p.updated_within = F.within;
    if (N.q.trim()) p.q = N.q.trim();
    return p;
  }
  let notesTimer;
  function fetchNotesSoon() { clearTimeout(notesTimer); notesTimer = setTimeout(fetchNotes, 250); }
  async function fetchNotes() {
    const seq = ++N.seq;
    N.loading = true;
    scheduleRender();
    const r = await api(`/api/notes/authoring${qs({ ...notesFilterParams(), sort: SORT_API[N.sort], limit: N.limit, offset: N.offset })}`);
    if (seq !== N.seq) return;
    N.loading = false;
    if (r.status === 200) { N.rows = r.body.notes || []; N.total = r.body.total || 0; N.error = null; } else { N.rows = []; N.total = 0; N.error = errMsg(r, 'Could not load notes'); }
    scheduleRender();
  }
  function rel(iso) {
    if (!iso) return '';
    const m = (Date.now() - new Date(iso).getTime()) / 60000;
    if (m < 1) return 'now';
    if (m < 60) return `${Math.round(m)} min`;
    const h = m / 60;
    if (h < 24) return `${Math.round(h)} h`;
    const d = h / 24;
    if (d < 7) return `${Math.round(d)} d`;
    if (d < 30) return `${Math.round(d / 7)} w`;
    if (d < 365) return `${Math.round(d / 30)} mo`;
    return `${Math.round(d / 365)} y`;
  }
  function filterSheet() {
    const sec = (f) => {
      const D = FDEF[f];
      return `<div class="fsec"><span class="lb">${D.l}</span><div class="chips">${D.o.map(([v, l]) => { const on = D.single ? N.F[f] === v : N.F[f].includes(v); return `<button class="fc" data-act="fset" data-k="${f}" data-v="${v}" aria-pressed="${on}">${l}</button>`; }).join('')}</div></div>`;
    };
    const inner = `<div class="shb">${Object.keys(FDEF).map(sec).join('')}
      <div class="fsec"><span class="lb">Sort by</span><div class="chips">${SORTS.map(([v, l]) => `<button class="fc" data-act="sortset" data-v="${v}" aria-pressed="${N.sort === v}">${l}</button>`).join('')}</div></div></div>`;
    const n = N.total;
    return sheetShell('Filters', 'Filters', inner, `<div class="shfoot"><button class="sec" data-act="freset">Reset</button><button class="pri" data-act="close">${N.loading ? 'Counting…' : `Show ${n} note${n === 1 ? '' : 's'}`}</button></div>`);
  }
  function notesPage() {
    const d = S.vp === 'desktop'; const L = N.rows; const A = activeChips();
    const sortL = SORTS.find((s) => s[0] === N.sort)[1];
    const chips = A.length ? `<div class="achips">${A.map(([f, v, l]) => `<button class="ac" data-act="frm" data-k="${f}" data-v="${v}" aria-label="Remove filter ${esc(l)}">${esc(l)} ${ic('x')}</button>`).join('')}<button class="clr" data-act="freset">Clear all</button></div>` : '';
    const sub = (n) => [n.type, n.pos, glossOf(n), rel(n.updated_at)].filter(Boolean).map(esc).join(' · ');
    const pct = (n) => (n.completeness && n.completeness.applicable ? Math.round(n.completeness.filled / n.completeness.applicable * 100) : 0);
    let rows;
    if (N.error) rows = `<div class="nores">${esc(N.error)}</div>`;
    else if (!L.length) rows = `<div class="nores">${N.loading ? 'Loading…' : (N.total ? 'No notes on this page — the filters changed under it.' : 'No notes match these filters.')}</div>`;
    else if (d) {
      rows = `<div class="tblw"><table class="tbl"><thead><tr><th>Text</th><th>Type</th><th>Part of speech</th><th>Translation</th><th>Origin</th><th>Status</th><th>Audio</th><th>Complete</th><th>Updated</th></tr></thead><tbody>
      ${L.map((n) => `<tr data-act="open" data-v="${esc(n.id)}" tabindex="0"><td>${esc(n.text)}</td><td>${esc(n.type)}</td><td>${n.pos ? esc(n.pos) : '<span style="color:var(--faint)">—</span>'}</td><td>${esc(glossOf(n))}</td><td>${esc(n.origin)}</td><td><span class="st ${n.status}">${n.status}</span></td><td style="color:var(--faint)">${n.audio_blob ? ic('snd', 's') : '—'}</td><td><span class="cbar" title="${n.completeness ? `${n.completeness.filled}/${n.completeness.applicable}` : ''}"><i style="width:${pct(n)}%"></i></span></td><td class="num">${esc(rel(n.updated_at))}</td></tr>`).join('')}</tbody></table></div>`;
    } else {
      rows = `<div class="nlist">${L.map((n) => `<button class="nrow" data-act="open" data-v="${esc(n.id)}"><div class="ntop"><span class="nhw">${esc(n.text)}</span><span class="ngl"><span class="${n.audio_blob ? '' : 'off'}" title="${n.audio_blob ? 'has audio' : 'no audio'}">${ic('snd')}</span><span class="sdot ${n.status}" title="${n.status}"></span></span></div><div class="nsub">${sub(n)}</div></button>`).join('')}</div>`;
    }
    const fb = d ? `<div class="fbar">${Object.keys(FDEF).map((f) => { const D = FDEF[f]; const c = D.single ? (N.F[f] !== 'any' ? 1 : 0) : N.F[f].length; return pickBtn(`f:${f}`, `${D.l}${c ? ` <b>${D.single ? D.o.find((o) => o[0] === N.F[f])[1] : c}</b>` : ''} ${ic('caret')}`, `fbx${c ? ' on' : ''}`); }).join('')}<span class="sp"></span>${pickBtn('sort', `${ic('sort')} ${sortL} ${ic('caret')}`, 'fbx')}</div>` : '';
    const from = N.total ? N.offset + 1 : 0; const to = Math.min(N.offset + N.limit, N.total);
    const page = Math.floor(N.offset / N.limit) + 1; const pages = Math.max(1, Math.ceil(N.total / N.limit));
    return `<div class="wrap"><div class="ph"><h1>Notes</h1><span class="n">${N.total}${N.all !== null ? ` of ${N.all}` : ''}</span><span class="sp"></span>
      ${d ? '<button class="btn-s" data-act="triage-these">Triage these</button>' : ''}<a class="btn-p" href="#/new-note">${ic('plus')} New note</a></div>
      <div class="srch"><label class="box">${ic('search')}<input class="in" id="srch" data-f="search" placeholder="Search text or translation" value="${esc(N.q)}"></label>
        ${d ? '' : `<button class="fbtn" data-act="fsheet">${ic('filter')} Filters ${A.length ? `<b>${A.length}</b>` : ''}</button>`}</div>
      ${fb}${chips}
      ${d ? '' : `<div class="lmeta"><span>${N.total} note${N.total === 1 ? '' : 's'}</span><span class="sp"></span>${pickBtn('sort', `${ic('sort')} ${sortL} ${ic('caret')}`, 'sortb')}</div>`}
      ${rows}
      ${!d && (A.length || N.q.trim()) ? `<div style="padding-top:12px"><button class="btn-s" data-act="triage-these">Triage these ${N.total}</button></div>` : ''}
      <div class="pager"><button data-act="page" data-v="-1" aria-label="Previous page" ${page <= 1 ? 'disabled' : ''}>‹</button><span class="pg">${page}</span><button data-act="page" data-v="1" aria-label="Next page" ${page >= pages ? 'disabled' : ''}>›</button><span>${from}–${to} of ${N.total}</span></div></div>`;
  }

  /* ---------------------------------------------------------- settings -- */
  // stabbur-senses-model SM15 (gate mockup "Settings → Prefill", 1-1).
  const PF_CTX = [['triage', 'Triage'], ['editor', 'Note editor']];
  const PF_KINDS = [['definitions', 'Definitions'], ['ipa', 'IPA'], ['audio', 'Audio'], ['expressions', 'Expressions']];
  function prefillSection(s) {
    const pf = s.prefill || {};
    const on = pf.on_open || {}; const ac = pf.auto_continue || {}; const st = pf.stages || {};
    const gate = pf.inflection_gate !== false;
    const tg = (act, k, val, label) => `<button class="tg" data-act="${act}" ${k ? `data-k="${k}"` : ''} aria-pressed="${val}" aria-label="${esc(label)}"></button>`;
    const step = (c) => { const n = ac[c] || 0; return `<div class="stepper"><button data-act="pf-delay" data-k="${c}" data-v="-1" aria-label="Shorter" ${n <= 0 ? 'disabled' : ''}>−</button><span>${n ? `${n} s` : 'Off'}</span><button data-act="pf-delay" data-k="${c}" data-v="1" aria-label="Longer" ${n >= 30 ? 'disabled' : ''}>+</button></div>`; };
    const sg = (k, fixed) => `<div class="seg">${[1, 2].map((v) => `<button ${fixed ? 'disabled' : `data-act="pf-stage" data-k="${k}" data-v="${v}"`} aria-pressed="${fixed ? v === 1 : (st[k] === 1 ? 1 : 2) === v}">Stage ${v}</button>`).join('')}</div>`;
    const stages = gate ? `<div class="pk"><div class="kh">Stage</div>
      <div class="si fix"><div class="t">Inflections</div>${sg('inflections', true)}</div>
      ${PF_KINDS.map(([k, l]) => `<div class="si"><div class="t">${l}</div>${sg(k)}</div>`).join('')}</div>` : '';
    return `<section class="sg2"><h2>Prefill ${saveStatusSpan('prefill')}</h2>
      <div class="si"><div class="t">Prefill on open</div><div class="ctl">${PF_CTX.map(([c, l]) => `<span class="tgl">${l}${tg('pf-open', c, on[c] === true || (c === 'triage' && on[c] !== false), `Prefill on open in ${l}`)}</span>`).join('')}</div></div>
      <div class="si"><div class="t">Continue automatically</div><div class="ctl">${PF_CTX.map(([c, l]) => `<span class="tgl">${l}${step(c)}</span>`).join('')}</div></div>
      <div class="si"><div class="t">Inflection gate</div>${tg('pf-gate', '', gate, 'Inflection gate')}</div>
      ${stages}</section>`;
  }
  // SM23 (senses mockup "Settings → Definitions", 1-1): drag order, on/off,
  // the language chips a provider returns, the base marker; Prefill N/M;
  // the sheet grouping.
  function definitionsSection(s) {
    const info = (s.providers || {}).definitions || { order: [], disabled: [] };
    const d = s.definitions || {};
    const avail = s.definition_languages_available || {};
    const dis = info.disabled || [];
    const base = info.order.find((p) => !dis.includes(p));
    const stp = (k, unit, lo, hi) => { const n = d[k] ?? lo; return `<div class="stepper"><button data-act="def-step" data-k="${k}" data-v="-1" ${n <= lo ? 'disabled' : ''} aria-label="Fewer ${unit}">−</button><span>${n}</span><button data-act="def-step" data-k="${k}" data-v="1" ${n >= hi ? 'disabled' : ''} aria-label="More ${unit}">+</button></div><span class="u">${unit}</span>`; };
    return `<section class="sg2"><h2>Definitions ${saveStatusSpan('definitions')}</h2>
      ${info.order.length ? `<ul class="plist defs" data-kind="definitions">${info.order.map((p, i) => { const off = dis.includes(p); const keep = keptLangs(p); return `<li data-p="${esc(p)}" class="${off ? 'off' : ''}"><span class="h" tabindex="0" role="button" aria-label="Move ${esc(p)}">${ic('drag')}</span><span class="o">${i + 1}</span><span class="nm">${esc(p)}</span>
        <span class="lgt">${(avail[p] || SENSE_LANGS).map((l) => `<button data-act="def-keep" data-p="${esc(p)}" data-v="${l}" aria-pressed="${keep.includes(l)}" aria-label="Keep ${l} from ${esc(p)}">${l}</button>`).join('')}</span>
        ${p === base ? '<span class="base">base</span>' : ''}<button class="tg" data-act="poff" data-k="definitions" data-v="${esc(p)}" aria-pressed="${!off}" aria-label="${esc(p)} on"></button></li>`; }).join('')}</ul>` : '<div class="nopara">No providers — smia did not list any for definitions.</div>'}
      <div class="pfr"><span class="lb2">Prefill</span>${stp('prefill_senses', 'senses', 1, 10)}${stp('prefill_examples', 'examples each', 0, 10)}</div>
      <div class="pfr"><span class="lb2">Sheet</span><div class="seg" role="group" aria-label="Group suggestions by">${[['provider', 'Provider'], ['pos', 'PoS']].map(([k, l]) => `<button data-act="s-grp" data-v="${k}" aria-pressed="${(d.grouping || 'provider') === k}">${l}</button>`).join('')}</div></div>
    </section>`;
  }
  function settingsPage() {
    const s = settings();
    if (!S.settings) return '<div class="wrap"><div class="ph"><h1>Settings</h1></div><div class="loading">Loading…</div></div>';
    const seg = (key, opts) => `<div class="seg">${opts.map(([v, l]) => `<button data-act="set" data-k="${key}" data-v="${v}" aria-pressed="${s[key] === v}">${l}</button>`).join('')}</div>`;
    // A stepper button is disabled either at the hard 1-10 bound or because
    // the move would break M <= K (design D5) — in which case the reason is
    // on the button and spelled out under the label too.
    const step = (key, offMinus, offPlus, why) => {
      const cur = s[key] || 1;
      const m = cur <= 1 || offMinus; const pl = cur >= 10 || offPlus;
      return `<div class="stepper"><button data-act="step" data-k="${key}" data-v="-1" aria-label="Fewer" ${m ? `disabled title="${esc(offMinus ? why : 'at least 1')}"` : ''}>−</button><span>${cur}</span><button data-act="step" data-k="${key}" data-v="1" aria-label="More" ${pl ? `disabled title="${esc(offPlus ? why : 'at most 10')}"` : ''}>+</button></div>`;
    };
    const custom = s.value_color_custom || '#c2185b';
    const providers = s.providers || {};
    return `<div class="wrap"><div class="ph"><h1>Settings</h1></div><div class="sets">
      <section class="sg2"><h2>Appearance ${saveStatusSpan('appearance')}</h2>
        <div class="si"><div class="t">Theme<small>Auto follows the device</small></div>${seg('theme', [['auto', 'Auto'], ['light', 'Light'], ['dark', 'Dark']])}</div>
        <div class="si"><div class="t">Value colour<small>the colour of everything you type</small></div><div class="swr">${[['blue', '#0b5cff'], ['teal', '#00897b'], ['violet', '#7c3aed'], ['orange', '#d9480f']].map(([k, c]) => `<button class="sw" data-act="set" data-k="value_color" data-v="${k}" aria-pressed="${s.value_color === k}" aria-label="${k}" title="${k}" style="--c:${c}"></button>`).join('')}<label class="sw swc" title="Custom" aria-pressed="${s.value_color === 'custom'}" style="--c:${esc(custom)}"><input type="color" id="s_valc" data-f="valc" value="${esc(custom)}" aria-label="Custom value colour"></label></div></div>
        <div class="si"><div class="t" style="flex:1 1 100%"><small>Preview</small><span style="color:var(--val);font-size:16px">komme i vei · get going</span></div></div></section>
      ${prefillSection(s)}
      <section class="sg2"><h2>Triage ${saveStatusSpan('triage')}</h2>
        <div class="si"><div class="t">Leaving a note<small>Send to back, Skip, Previous</small></div>${seg('triage_navigate_save', [['autosave', 'Autosave'], ['manual', 'Manual']])}</div></section>
      ${definitionsSection(s)}
      <section class="sg2"><h2>Provider order</h2><p class="hint">Drag to reorder. The first enabled provider prefills; suggestion sheets list them in this order.</p>
        ${settingsKinds().map(([k, label]) => {
    const info = providers[k] || { order: [], disabled: [] };
    const hint = k === 'links' ? '<small>forvo and filmot open externally, from the audio sheet</small>' : '';
    return `<div class="pk"><div class="kh">${label}${hint}${saveStatusSpan(k)}</div>
          ${info.order.length ? `<ul class="plist" data-kind="${k}">${info.order.map((p, i) => { const off = (info.disabled || []).includes(p); return `<li data-p="${esc(p)}" class="${off ? 'off' : ''}"><span class="h" tabindex="0" role="button" aria-label="Move ${esc(p)}">${ic('drag')}</span><span class="o">${i + 1}</span><span class="nm">${esc(p)}</span>${LINKP.includes(p) ? '<span class="lk">link</span>' : ''}<button class="tg" data-act="poff" data-k="${k}" data-v="${esc(p)}" aria-pressed="${!off}" aria-label="Enable ${esc(p)}"></button></li>`; }).join('')}</ul>` : '<div class="nopara">No providers — smia did not list any for this kind.</div>'}</div>`;
  }).join('')}</section>
      <section class="sg2"><h2>Lookups ${saveStatusSpan('lookups')}</h2>
        <div class="si"><div class="t">Query starts prefilled<small>per-provider queries start from the shared one</small></div><button class="tg" data-act="qpre" aria-pressed="${s.override_prefill !== false}" aria-label="Query starts prefilled"></button></div>
        <div class="si"><div class="t">Translation languages</div><input class="txt-in" id="s_langs" data-f="langs" value="${esc((s.default_target_langs || []).join(', '))}" aria-label="Translation languages"></div>
        <div class="si"><div class="t">YouTube clip window<small>seconds captured before and after a pasted link's timecode — not symmetrical</small></div><div style="display:flex;gap:16px;align-items:center"><label style="display:flex;gap:6px;align-items:center;font-size:13px;color:var(--mute)">Before<input class="num-in" type="number" min="1" max="30" id="s_ytclip_before" data-f="ytclipBefore" value="${s.youtube_clip_before_sec || 5}" aria-label="Seconds before the timecode"></label><label style="display:flex;gap:6px;align-items:center;font-size:13px;color:var(--mute)">After<input class="num-in" type="number" min="1" max="30" id="s_ytclip_after" data-f="ytclipAfter" value="${s.youtube_clip_after_sec || 5}" aria-label="Seconds after the timecode"></label></div></div></section>
    </div></div>`;
  }

  /* ----------------------------------------------------------- grammar -- */
  function grammarPage() {
    if (S.id) {
      if (G.loading || (!G.rule && !G.isNew)) return `<div class="wrap"><a class="back" href="#/grammar">${ic('back')} Grammar</a><div class="loading">${G.loading ? 'Loading…' : 'This rule does not exist.'}</div></div>`;
      const usedBy = G.used;
      return `<div class="wrap"><a class="back" href="#/grammar">${ic('back')} Grammar</a><div class="gdet" style="padding-top:10px">
        <textarea class="ttl" id="g_t" data-f="gtitle" rows="1" aria-label="Title" placeholder="Rule title">${esc(G.title)}</textarea>
        <div class="f"><div class="fl"><label for="g_b">Explanation</label><span class="grow"></span><button class="pqb" data-act="gedit">${G.edit ? 'Show rendered' : `${ic('pen', 's')} Edit HTML`}</button></div>${G.edit ? `<textarea class="in htmlsrc" id="g_b" rows="8" data-f="ghtml" placeholder="<p>…</p>">${esc(G.html)}</textarea>` : `<div class="rhtml">${sanitizeHtml(G.html) || '<span class="nopara">No explanation yet</span>'}</div>`}</div>
        ${G.isNew ? '' : `<div class="f"><div class="fl"><span class="lb">Used by ${usedBy.length} note${usedBy.length === 1 ? '' : 's'}</span></div><div class="linked">${usedBy.map((n) => `<a class="chip" href="#/notes/${esc(n.id)}">${esc(n.text)}</a>`).join('') || '<span class="nopara">No notes yet</span>'}</div></div>`}
        <div style="display:flex;gap:10px;padding-top:8px">${G.isNew ? '' : '<button class="btn-s" data-act="grdel" style="color:var(--danger)">Delete</button>'}<span style="flex:1"></span><button class="btn-p" data-act="grsave">${G.isNew ? 'Create rule' : 'Save rule'}</button></div></div></div>`;
    }
    const list = G.list;
    return `<div class="wrap"><div class="ph"><h1>Grammar</h1><span class="n">${list ? `${list.length} rule${list.length === 1 ? '' : 's'}` : ''}</span><span class="sp"></span><a class="btn-p" href="#/grammar/new">${ic('plus')} New rule</a></div>
      <div class="glist">${list ? (list.map((r) => `<a class="grow2" href="#/grammar/${r.id}" style="color:inherit;text-decoration:none"><b>${esc(r.title)}</b><small>${r.usage_count} note${r.usage_count === 1 ? '' : 's'}</small></a>`).join('') || '<div class="nores">No grammar rules yet.</div>') : '<div class="loading">Loading…</div>'}</div></div>`;
  }

  /* -------------------------------------------------------- queue sheet -- */
  const QUEUE_SORT_LABELS = [['updated_asc', 'Oldest updated'], ['updated_desc', 'Newest updated'], ['created_asc', 'Oldest created'], ['created_desc', 'Newest created'], ['text_asc', 'A–Z'], ['text_desc', 'Z–A'], ['complete_asc', 'Least complete'], ['complete_desc', 'Most complete']];
  const PRESENCE_FIELDS = [['audio_blob', 'Audio'], ['transcription', 'IPA'], ['inflections', 'Inflections'], ['senses', 'Senses'], ['unsorted_examples', 'Unsorted examples'], ['translations', 'Translations'], ['headword', 'Headword']];
  function openQueueEditor(asNew) {
    const q = activeQueue();
    const isNew = asNew || !q || q.builtin || q.adhoc;
    S.sheet = {
      kind: 'queue', anim: true,
      qe: { id: q && !isNew ? q.id : null, isNew, builtin: !!(q && q.builtin), name: q && !q.builtin ? (q.name || '') : '', filters: { ...((q && q.filters) || {}) }, sort: (q && q.sort) || 'updated_asc' },
    };
  }
  function queueSheet() {
    const qe = S.sheet.qe; const f = qe.filters;
    const multi = (key) => String(f[key] || '').split(',').map((x) => x.trim()).filter(Boolean);
    const chips = (key, opts, single) => `<div class="chips">${opts.map(([v, l]) => {
      const on = single ? String(f[key] || '') === v : multi(key).includes(v);
      return `<button class="fc" data-act="qset" data-k="${key}" data-v="${esc(v)}" data-single="${single ? 1 : ''}" aria-pressed="${on}">${esc(l)}</button>`;
    }).join('')}</div>`;
    const sec = (label, html) => `<div class="fsec"><span class="lb">${label}</span>${html}</div>`;
    const inner = `<div class="shb">
      ${sec('Name', `<input class="in qname" data-f="qname" value="${esc(qe.name)}" placeholder="Name this queue" aria-label="Queue name">`)}
      ${qe.builtin && !qe.isNew ? '' : ''}
      ${sec('Status', chips('status', [['', 'Any'], ['draft', 'Draft'], ['ready', 'Ready']], true))}
      ${sec('Type', chips('type', TYPES.map((t) => [t, t])))}
      ${sec('Origin', chips('origin', [['manual', 'Manual'], ['capture', 'Capture'], ['import', 'Import']]))}
      ${sec('Part of speech', chips('pos', POS.map((t) => [t, t])))}
      ${sec('Source language', chips('source_lang', [['', 'Any'], ['no', 'no'], ['de', 'de'], ['en', 'en']], true))}
      ${sec('Updated since', chips('updated_since', [['', 'Any time'], ['24h', '24 hours'], ['7d', '7 days'], ['30d', '30 days']], true))}
      ${PRESENCE_FIELDS.map(([key, label]) => sec(label, chips(`${key}_presence`, [['', 'Any'], ['missing', 'Missing'], ['has', 'Has']], true))).join('')}
      ${sec('Text search', `<input class="in" data-f="qq" value="${esc(f.q || '')}" placeholder="Text, headword or translation" aria-label="Text search">`)}
      ${sec('Order the belt by', `<div class="chips">${QUEUE_SORT_LABELS.map(([v, l]) => `<button class="fc" data-act="qsort" data-v="${v}" aria-pressed="${qe.sort === v}">${l}</button>`).join('')}</div>`)}
      <div class="shf">${qe.isNew ? (activeQueue() && activeQueue().builtin ? 'A built-in queue cannot be edited — this saves a new queue.' : 'Saved as a new queue.') : 'The order is stored with the queue, not globally.'}</div></div>`;
    const foot = `<div class="shfoot">${qe.isNew ? '<button class="sec" data-act="close">Cancel</button>' : '<button class="sec" data-act="qdel" style="color:var(--danger)">Delete queue</button>'}<button class="pri" data-act="qsave">${qe.isNew ? 'Save as new queue' : 'Save queue'}</button></div>`;
    return sheetShell('Queue', qe.isNew ? 'New queue' : 'Edit queue', inner, foot);
  }

  /* ------------------------------------------------------- main render -- */
  const editorCtx = () => (['triage', 'note', 'new'].includes(S.page) ? S.page : null);
  function captureFocus() {
    const el = document.activeElement;
    // A senses line or example being typed in (contenteditable): its key
    // and the caret's offset in its text.
    if (el && app.contains(el) && el.dataset && el.dataset.ed) {
      let start = null;
      const sel = window.getSelection();
      if (sel && sel.rangeCount && el.contains(sel.anchorNode)) { const r = document.createRange(); r.selectNodeContents(el); r.setEnd(sel.anchorNode, sel.anchorOffset); start = r.toString().length; }
      return { sel: `[data-ed="${CSS.escape(el.dataset.ed)}"]`, start, ed: true };
    }
    if (!el || !app.contains(el) || !['INPUT', 'TEXTAREA'].includes(el.tagName)) return null;
    let sel = null;
    if (el.id) sel = `#${CSS.escape(el.id)}`;
    else if (el.dataset.f) {
      sel = `[data-f="${el.dataset.f}"]`;
      ['i', 'k', 'p'].forEach((a) => { if (el.dataset[a] !== undefined) sel += `[data-${a}="${CSS.escape(el.dataset[a])}"]`; });
    }
    if (!sel) return null;
    let start = null; let end = null;
    try { start = el.selectionStart; end = el.selectionEnd; } catch { /* color inputs */ }
    return { sel, start, end };
  }
  function restoreFocus(fc) {
    if (!fc) return;
    const el = app.querySelector(fc.sel);
    if (!el) return;
    el.focus({ preventScroll: true });
    if (fc.ed) { placeCaret(el, fc.start); return; }
    try { if (fc.start !== null) el.setSelectionRange(fc.start, fc.end); } catch { /* ignore */ }
  }
  function placeCaret(el, at) {
    const sel = window.getSelection(); const r = document.createRange();
    const tn = el.firstChild;
    if (tn && tn.nodeType === 3 && at !== null && at !== undefined) r.setStart(tn, Math.min(at, tn.length));
    else { r.selectNodeContents(el); r.collapse(false); }
    r.collapse(true);
    sel.removeAllRanges(); sel.addRange(r);
  }
  function focusEd(k) { const el = app.querySelector(`[data-ed="${CSS.escape(k)}"]`); if (el) { el.focus(); placeCaret(el, null); } }
  let renderQueued = false;
  function scheduleRender() {
    // Never under a senses drag: re-rendering would drop the drag source.
    if (SDR) { SDR.pend = true; return; }
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(() => { renderQueued = false; render(); });
  }
  function render(opts = {}) {
    document.documentElement.classList.toggle('vp-phone', S.vp === 'phone');
    document.documentElement.classList.toggle('vp-desktop', S.vp === 'desktop');
    const sc = app.querySelector('.scroll'); const st = (!opts.top && sc) ? sc.scrollTop : 0;
    const shb = app.querySelector('.shb'); const shst = shb ? shb.scrollTop : 0;
    const fc = opts.top ? null : captureFocus();
    const ctx = editorCtx();
    const navAt = { triage: 'triage', note: 'notes', new: 'notes', notes: 'notes', dups: 'dups', settings: 'settings', grammar: 'grammar' }[S.page];
    const top = `<div class="wrap"><div class="top"><a class="wm" href="#/notes">stabbur<i>.</i></a><nav class="nav">${NAV.map(([k, l]) => `<a href="#/${k}" ${navAt === k ? 'aria-current="page"' : ''}>${l}</a>`).join('')}</nav></div></div>`;
    const main = ctx ? editorPage(ctx) : S.page === 'notes' ? notesPage() : S.page === 'dups' ? dupPage() : S.page === 'settings' ? settingsPage() : grammarPage();
    app.classList.toggle('docked', S.vp === 'desktop' && !!ctx && !!E && !!S.sheet && S.sheet.kind === 'definitions');
    app.innerHTML = `<div class="scroll" id="scroll">${top}${main}</div>${ctx && E ? bar(ctx) : ''}${pop()}${sheet()}${sOverlay()}${menuHtml()}`;
    app.appendChild(toastEl);
    app.querySelector('.scroll').scrollTop = st;
    const nb = app.querySelector('.shb');
    if (nb && S.sheet && !S.sheet.anim) nb.scrollTop = shst;
    if (S.sheet) S.sheet.anim = false; // the open animation runs once, on the first render only
    autosize(); bindDrag(); bindWave(); restoreFocus(fc);
    if (ctx && E) checkIdentical();
    ensureRefill();
    document.title = ctx && E ? `${E.f.text || 'New note'} — stabbur` : `${({ notes: 'Notes', dups: 'Duplicates', settings: 'Settings', grammar: 'Grammar', triage: 'Triage', note: 'Note', new: 'New note' })[S.page] || 'stabbur'} — stabbur`;
  }
  function autosize() {
    app.querySelectorAll('textarea.in,textarea.ttl').forEach((t) => { t.style.height = 'auto'; t.style.height = `${t.scrollHeight}px`; });
    if (!CSS.supports('field-sizing', 'content')) app.querySelectorAll('textarea.hw').forEach((t) => { t.style.height = 'auto'; t.style.height = `${t.scrollHeight}px`; });
  }

  /* ----------------------------------------------------- editor actions -- */
  // A part-of-speech change keeps what was typed into fields both shapes
  // share; with nothing typed, a return to the stored part of speech brings
  // the stored paradigm back.
  function setPos(v, fromPrefill) {
    const old = E.f.pos;
    E.f.pos = v;
    E.customPos = false;
    E.shapeSeen = v; // menu, sheet and prefill reshape the form's paradigm themselves
    const typed = shapeKeys(v).some((k) => hasText(E.f.inflections[k]));
    if (!typed && E.stored && E.stored.pos === v) E.f.inflections = { ...E.f.inflections, ...normInfl(E.stored.inflections) };
    if (!fromPrefill) delete E.prov.pos;
    // note-triage: a changed part of speech reshapes the paradigm to a fresh
    // set of gaps, so the triage belt re-runs the inflections walk at once.
    if (E.ctx === 'triage' && v && v !== old && SHAPES[v]) prefillInflectionsOnly();
  }
  function appendTranscription(value) {
    const current = E.f.transcription.trim();
    if (!current) { E.f.transcription = value; return; }
    // Already present anywhere as a contiguous run of tokens: not again.
    const parts = current.split(/\s+/); const wanted = value.trim().split(/\s+/);
    if (parts.some((_, i) => wanted.every((w, j) => parts[i + j] === w))) return;
    E.f.transcription = `${current} ${value}`;
  }
  // The inflections "Use" is the paradigm apply: it sets the part of speech
  // only when the note has none, then fills every field the resulting shape
  // has (and the noun's article from its indefinite form).
  function applyParadigm(c) {
    const mapped = canonicalPos(c.pos);
    if (!E.f.pos && mapped) setPos(mapped, true);
    const keys = shapeKeys(E.f.pos);
    if (keys.length) E.shapeSeen = E.f.pos; // the paradigm is now the form's own
    let filled = 0;
    keys.forEach((k) => { if (c.v[k] !== undefined) { E.f.inflections[k] = normalizeInflectionValue(k, String(c.v[k])); filled += 1; } });
    if (keys.includes('article') && !hasText(E.f.inflections.article)) {
      const art = deriveArticleToken(c.v);
      if (art) { E.f.inflections.article = art; filled += 1; }
    }
    return filled;
  }
  function setAudio(sha, from, provName) {
    E.f.audio_blob = sha;
    E.f.audio_sel_ms = null;
    E.audioFrom = from;
    if (provName) E.prov.audio = provName;
    loadWave(sha);
  }
  async function useCand(p, i) {
    const k = S.sheet.kind; const st = E.cands[k];
    const c = st && st.P[p] && st.P[p].list[i];
    if (!c) return;
    let msg = `Used from ${p}`;
    if (k === 'pos') { setPos(c.v); }
    else if (k === 'ipa') { if (c.asm) E.f.transcription = c.v; else { appendTranscription(c.v); msg = `Appended from ${p}`; } }
    else if (k === 'translations') { E.f.translations.push({ lang: c.lang, text: c.v }); msg = `Added ${c.lang.toUpperCase()} translation from ${p}`; }
    else if (k === 'inflections') { const n = applyParadigm(c); msg = n ? `${n} form${n === 1 ? '' : 's'} filled from ${p}` : `Nothing to apply from ${p}`; }
    else if (k === 'stt') {
      // `text` is the note's primary content: replacing a different text
      // asks once, in place (stt-text-suggest D5), never through a dialog.
      const key = `${p}:${i}`;
      if (E.f.text.trim() && E.f.text.trim() !== c.v && S.sheet.confirmStt !== key) { S.sheet.confirmStt = key; render(); return; }
      E.f.text = c.v;
      if (!E.headwordDirty) E.f.headword = deriveLemmaGuess(c.v);
    } else if (k === 'audio') {
      S.sheet.busy = `${p}:${i}`; render();
      const r = await api('/api/enrich/tts/use', jsonReq('POST', { sha256: c.sha }));
      if (!S.sheet) return;
      S.sheet.busy = null;
      if (r.status !== 200 || !r.body || !r.body.sha256) { render(); toast(errMsg(r, 'Could not fetch that candidate’s audio')); return; }
      setAudio(r.body.sha256, p, p);
      E.usedSha = c.sha; E.usedBlob = r.body.sha256;
    }
    E.prov[k === 'stt' ? 'stt' : k] = p;
    if (['pos', 'inflections', 'audio', 'stt'].includes(k)) S.sheet = null;
    render();
    toast(msg);
  }

  /* ----------------------------------------------------------- prefill -- */
  // Fills gaps, never opinions (note-triage D5), walking the operator's
  // provider order (D4) within each field. The FIELDS no longer wait for
  // one another (design D1): every step starts at once and writes its field
  // the moment the provider it will use has answered. Part of speech is the
  // one dependency — inflections need its shape, translations and audio are
  // ordered by it — so those three start once it has settled. Each step is
  // still on its own, so one failing provider cannot take the rest down.
  function assembleFromTokens(tokens) {
    if (!Array.isArray(tokens) || !tokens.length) return null;
    const parts = tokens.map((t) => {
      const first = Array.isArray(t.candidates) && t.candidates.length ? t.candidates[0] : null;
      return first ? (first.ipa || first.phonemic || first.phonetic || TRANSCRIPTION_GAP) : TRANSCRIPTION_GAP;
    });
    return parts.every((x) => x === TRANSCRIPTION_GAP) ? null : parts.join(' ');
  }
  // Every step takes `force`: the gap-filling Prefill passes it falsy and
  // keeps its "already has a value" guards; Force prefill passes it true,
  // which skips exactly those guards and nothing else (design D7).
  const PREFILL_STEPS = {
    async pos(force) {
      if ((E.f.pos && !force) || !defaultQuery('pos')) return false;
      const hit = await walkKind('pos', force, (P) => P.list.map((c) => c.v).find(Boolean) || null);
      if (!hit) return false;
      setPos(hit.v, true);
      E.prov.pos = hit.p;
      return true;
    },
    async ipa(force) {
      if ((E.f.transcription.trim() && !force) || !defaultQuery('ipa')) return false;
      const hit = await walkKind('ipa', force, (P) => {
        if (P.perWord) return P.joined || assembleFromTokens(P.tokens) || null;
        return P.list.length ? P.list[0].v : null;
      });
      if (!hit) return false;
      const assembled = !!hit.P.perWord && !hit.P.joined;
      E.f.transcription = hit.v;
      E.prov.ipa = assembled ? `${hit.p} (assembled)` : hit.p;
      return true;
    },
    // Each language is walked in ITS OWN provider order (design D4).
    async translations(force) {
      if (!defaultQuery('translations')) return false;
      const langs = targetLangs();
      const have = new Set(E.f.translations.filter((t) => hasText(t.text)).map((t) => (t.lang || '').toLowerCase()));
      const missing = force ? langs.slice() : langs.filter((l) => !have.has(l.toLowerCase()));
      if (!missing.length) return false;
      // Each language walks its OWN provider order (design D4) and fills as
      // soon as that language's top answering provider has replied — the
      // languages do not wait for each other either.
      const started = kindState('translations', force);
      const results = await Promise.all(missing.map(async (lang) => {
        const hit = await walkKind('translations', force, (P) => {
          const c = orderByPos((P.list || []).filter((x) => x.lang === lang), E.f.pos)[0];
          return c && c.v ? c.v : null;
        }, lang, started);
        return { lang, hit };
      }));
      if (!E || E.cands.translations !== started) return false;
      let any = false;
      results.forEach(({ lang, hit }) => {
        if (!hit) return;
        // A language's old rows go ONLY once a replacement is in hand.
        // Clearing first and discovering afterwards that no provider
        // answered would delete the operator's translations and then report
        // that nothing was filled — this house's defining defect.
        E.f.translations = E.f.translations.filter((t) => hasText(t.text)
          && !(force && (t.lang || '').toLowerCase() === lang.toLowerCase()));
        E.f.translations.push({ lang, text: hit.v });
        E.prov.translations = hit.p;
        any = true;
      });
      return any;
    },
    async inflections(force) {
      if (!SHAPES[E.f.pos] || !E.f.headword.trim()) return false;
      const hit = await walkKind('inflections', force, (P) => (P.list[0] && P.list[0].v ? P.list[0] : null));
      const c = hit && hit.v;
      if (!c || !c.v) return false;
      let any = false;
      shapeKeys(E.f.pos).forEach((k) => {
        if ((force || !hasText(E.f.inflections[k])) && c.v[k]) { E.f.inflections[k] = normalizeInflectionValue(k, String(c.v[k])); any = true; }
      });
      if (shapeKeys(E.f.pos).includes('article') && (force || !hasText(E.f.inflections.article))) {
        const art = deriveArticleToken(c.v);
        if (art) { E.f.inflections.article = art; any = true; }
      }
      if (any) { E.prov.inflections = hit.p; E.shapeSeen = E.f.pos; }
      return any;
    },
    // Only a real recording (a sha256) auto-attaches; manual-link providers
    // answer nothing and are walked past.
    async audio(force) {
      if ((E.f.audio_blob && !force) || !defaultQuery('audio')) return false;
      const hit = await walkKind('audio', force, (P) => {
        const top = orderByPos(P.list || [], E.f.pos)[0];
        return top && top.sha ? top : null;
      });
      const c = hit && hit.v;
      if (!c || !c.sha) return false;
      const e0 = E;
      const before = E.f.audio_blob;
      const r = await api('/api/enrich/tts/use', jsonReq('POST', { sha256: c.sha }));
      if (E !== e0 || r.status !== 200 || !r.body || !r.body.sha256) return false;
      // Unconditional, force included: "replace what was there" is about the
      // value this walk started from, never about a recording the operator
      // attached (or dropped) WHILE it was running.
      if (E.f.audio_blob !== before) return false;
      setAudio(r.body.sha256, hit.p, hit.p);
      E.usedSha = c.sha; E.usedBlob = r.body.sha256;
      return true;
    },
  };
  // SM25: Senses Prefill. The base provider is the first enabled
  // Definitions provider that answers; it gives the senses of smia's
  // LEADING (pos, gender) candidate, at most N senses and M examples each,
  // only that provider's ticked languages. It never merges across
  // providers, and a note that already has senses is left alone unless
  // Force is used (which replaces them).
  PREFILL_STEPS.senses = async (force) => {
    if ((E.f.senses.length && !force) || !defaultQuery('definitions')) return false;
    const d = settings().definitions || {};
    const N = Number.isInteger(d.prefill_senses) ? d.prefill_senses : 3;
    const M = Number.isInteger(d.prefill_examples) ? d.prefill_examples : 2;
    const hit = await walkKind('definitions', force, (P) => {
      const cd = (P.cands || [])[0];
      if (!cd) return null;
      const items = cd.senses.map(keptSug).filter(sugHasDef).slice(0, N);
      return items.length ? items : null;
    });
    if (!hit || (E.f.senses.length && !force)) return false;
    E.f.senses = [];
    E.sx.used = {};
    hit.v.forEach((x) => {
      const c = newSense({ ...x, examples: x.examples.slice(0, M) });
      E.sx.used[x.id] = c._id;
    });
    return true;
  };
  // Which field-filling step serves which lookup kind. `expressions` has no
  // step yet: Item F adds `PREFILL_STEPS.expressions` (a count only, SM34)
  // and it is picked up by both phases with no other change.
  const STEP_KIND = { pos: 'pos', ipa: 'ipa', translations: 'translations', inflections: 'inflections', audio: 'audio', senses: 'definitions', expressions: 'expressions' };
  const STAGE_KINDS = ['definitions', 'ipa', 'audio', 'expressions'];
  const STAGE_STEP = { definitions: 'senses', ipa: 'ipa', audio: 'audio', expressions: 'expressions' };
  // SM15: the Stage 1 / Stage 2 choice per kind; with the gate off every
  // kind is one phase.
  const stageOf = (kind) => ((((settings().prefill || {}).stages) || {})[kind] === 1 ? 1 : 2);
  const PREFILL_ORDER = ['pos', 'ipa', 'translations', 'inflections', 'audio', 'senses', 'expressions'];
  // Runs the named steps concurrently (design D1 of the earlier prefill
  // work); `after[name]` is a step it must wait for (part of speech, in the
  // single phase). Resolves to the number of fields filled.
  async function runSteps(names, force, after = {}) {
    const e0 = E;
    const live = names.filter((n) => PREFILL_STEPS[n] && kindApplies(STEP_KIND[n]));
    live.forEach((n) => { E.pend[STEP_KIND[n]] = true; });
    // Warm-up: every kind starts at once, so the sparkle counts fill in even
    // for a field the walk will skip. Not under force (see kindState).
    if (!force) live.forEach((n) => { const k = STEP_KIND[n]; if (API_KIND[k] && defaultQuery(k)) kindState(k, false); });
    scheduleRender();
    const promises = {};
    const run = (name) => (async () => {
      if (after[name]) await promises[after[name]];
      if (E !== e0) return false;
      try { return await PREFILL_STEPS[name](force); } catch (err) { console.error('prefill step failed:', name, err); return false; } finally { if (E === e0) { delete E.pend[STEP_KIND[name]]; scheduleRender(); } }
    })();
    live.forEach((n) => { promises[n] = run(n); });
    let filled = 0;
    await Promise.all(live.map(async (n) => { if (await promises[n]) filled += 1; }));
    return filled;
  }
  // `onOpen` is a Prefill run by "Prefill on open" — the only one the
  // automatic continue may follow (SM15, SM-B08).
  async function prefill(force, onOpen) {
    if (!E || E.prefilling) return;
    if (gateOpen()) { toast('Continue first'); return; }
    const e0 = E;
    S.menu = null;
    // SM12: every Prefill on a word note goes through the gate.
    if (gateOn()) { openGate(!!force, !!onOpen); return; }
    E.prefilling = true;
    // The lemma is what the inflections and part-of-speech lookups query
    // from, so Prefill derives it itself rather than refusing for want of
    // one (design D2) — a note whose lemma the operator cleared still
    // prefills.
    if (typeHas('headword') && !E.f.headword.trim()) {
      const guess = deriveLemmaGuess(E.f.text);
      if (guess) { E.f.headword = guess; E.prov.headword = 'derived from text'; }
    }
    render();
    // SM-B10: the single phase. Only part of speech has dependents —
    // inflections need its shape, and the others take it as smia's hint.
    const filled = await runSteps(PREFILL_ORDER, force, { translations: 'pos', inflections: 'pos', audio: 'pos', senses: 'pos', expressions: 'pos' });
    if (E !== e0) return;
    finishPrefill(force, filled);
  }
  function finishPrefill(force, filled) {
    E.prefilling = false;
    render();
    if (force) toast(filled ? `Force-filled ${filled} field${filled > 1 ? 's' : ''}, replacing what was there` : 'No provider answered for this note');
    else toast(filled ? `Prefilled ${filled} empty field${filled > 1 ? 's' : ''}` : 'Nothing empty to prefill');
  }

  /* ----------------------------------------------- the gate, behaviour -- */
  let gateTick = null;
  const gateCtx = () => (E.ctx === 'triage' ? 'triage' : 'editor');
  // smia writes a noun's headword with its article (`en tank`); the article
  // is the paradigm's own slot (SM9), so the headword is the bare noun.
  function stripArticle(hw, pos) {
    const t = String(hw || '').trim();
    if (pos !== 'substantiv') return t;
    const m = /^(?:en|ei|et)(?:\/(?:en|ei|et))*\s+(.+)$/i.exec(t);
    return m ? m[1] : t;
  }
  const formParadigm = (pos) => Object.fromEntries(shapeKeys(pos).map((k) => [k, E.f.inflections[k] || '']));
  async function openGate(force, onOpen) {
    const e0 = E;
    const pf = settings().prefill || {};
    const ctx = gateCtx();
    // SM15: the countdown runs only where that context's Prefill on open
    // is on, and only for the Prefill that ran on open.
    const secs = onOpen && (pf.on_open || {})[ctx] && ((pf.auto_continue || {})[ctx] || 0) > 0 ? pf.auto_continue[ctx] : 0;
    const text = E.f.text.trim();
    // SM12: a stored headword + part of speech is the Used row.
    const stored = E.f.headword.trim() && E.f.pos ? { hw: E.f.headword.trim(), pos: E.f.pos, par: formParadigm(E.f.pos) } : null;
    E.gate = { open: true, force, loading: true, query: text, cands: stored ? [{ ...stored, note: true }] : [], sel: stored ? 0 : -1, mode: 'pick', edit: null, menu: false, run: secs > 0, left: secs, delay: secs, error: null };
    E.s1q = {};
    S.tab = 'word';
    clearInterval(gateTick);
    if (secs) gateTick = setInterval(tickGate, 1000);
    // SM13: a kind moved to Stage 1 runs now, on the text as written.
    const s1 = STAGE_KINDS.filter((k) => stageOf(k) === 1 && PREFILL_STEPS[STAGE_STEP[k]] && kindApplies(k));
    s1.forEach((k) => { E.s1q[k] = text; });
    E.prefilling = true;
    E.stage1 = runSteps(s1.map((k) => STAGE_STEP[k]), force);
    render();
    const lang = smiaLang(E.f.source_lang);
    const provs = kindProviders('inflections').enabled;
    const answers = await Promise.all(provs.map((p) => enrich('inflections', p, { query: text, lang }, force).then((r) => [p, r])));
    if (E !== e0 || !E.gate || !E.gate.open) return;
    const G = E.gate;
    // ONE smia box: every enabled provider's candidates in provider order,
    // a reading another provider already gave dropped.
    const seen = new Map(); const cands = []; const errs = [];
    answers.forEach(([p, r]) => {
      if (r.status !== 200 || !r.body || !Array.isArray(r.body.candidates)) { errs.push(`${p}: ${errMsg(r, 'Lookup failed')}`); return; }
      r.body.candidates.forEach((c) => {
        const pos = canonicalPos(c.pos) || c.pos || '';
        const hw = stripArticle(c.headword, pos);
        // The same reading (headword, part of speech, a noun's article) from
        // a LATER provider is dropped; one provider's own homographs stay.
        const key = `${hw.toLowerCase()}|${pos}|${(c.paradigm || {}).article || ''}`;
        if (!hw || (seen.has(key) && seen.get(key) !== p)) return;
        seen.set(key, p);
        cands.push({ hw, pos, par: { ...(c.paradigm || {}) }, prov: p });
      });
    });
    let sel = cands.length ? 0 : -1;
    let list = cands;
    if (stored) {
      const i = cands.findIndex((c) => c.hw === stored.hw && c.pos === stored.pos);
      if (i >= 0) sel = i; else { list = [{ ...stored, note: true }, ...cands]; sel = 0; }
    }
    // A row the operator already picked while the lookup ran stays picked.
    const prev = G.sel >= 0 ? G.cands[G.sel] : null;
    if (prev && G.picked) { const j = list.findIndex((c) => c.hw === prev.hw && c.pos === prev.pos); if (j >= 0) sel = j; }
    G.cands = list; G.sel = sel; G.loading = false;
    G.error = errs.length && errs.length === provs.length ? errs.join(' · ') : null;
    if (!provs.length) G.error = 'No inflections provider is switched on — Settings → Provider order';
    E.prefilling = false;
    render();
    const n1 = await E.stage1;
    if (E === e0) { E.s1filled = n1; scheduleRender(); }
  }
  function tickGate() {
    const G = E && E.gate;
    if (!G || !G.open || !G.run) { clearInterval(gateTick); return; }
    G.left -= 1;
    if (G.left <= 0) { clearInterval(gateTick); agreeGate(); return; }
    paintRing();
  }
  function stopGate() { if (E && E.gate) { E.gate.run = false; clearInterval(gateTick); } }
  // Continue: the agreed headword, part of speech and paradigm land in the
  // Word section, then Stage 2 asks every other kind for THAT headword
  // with the part of speech as smia's hint (SM14).
  async function agreeGate() {
    const G = E && E.gate;
    if (!G || !G.open) return;
    clearInterval(gateTick);
    const e0 = E;
    const c = G.mode === 'edit' ? G.edit : G.cands[G.sel];
    if (c && !c.note) {
      const pos = c.pos || '';
      E.f.headword = String(c.hw || '').trim();
      E.headwordDirty = true;
      E.f.pos = pos;
      E.customPos = !!pos && !POS.includes(pos);
      if (SHAPES[pos]) {
        shapeKeys(pos).forEach((k) => { E.f.inflections[k] = c.par[k] != null ? String(c.par[k]) : ''; });
        E.shapeSeen = pos;
      }
    }
    G.open = false;
    E.gate = null;
    E.s1q = {};
    E.prefilling = true;
    render();
    afterEdit();
    const kinds = STAGE_KINDS.filter((k) => stageOf(k) === 2);
    const filled = await runSteps(kinds.map((k) => STAGE_STEP[k]), G.force);
    if (E !== e0) return;
    finishPrefill(G.force, filled + (E.s1filled || 0));
    E.s1filled = 0;
  }
  async function prefillInflectionsOnly() {
    const e0 = E;
    try { if (await PREFILL_STEPS.inflections() && E === e0) render(); } catch (err) { console.error(err); }
  }

  /* -------------------------------------------------------------- triage -- */
  const TRIAGE_QUEUE_PAGE = 200;
  const TRIAGE_QUEUE_MAX = 5000;
  function queueParams(queue) {
    const params = { limit: TRIAGE_QUEUE_PAGE, sort: (queue && queue.sort) || 'updated_asc' };
    Object.entries((queue && queue.filters) || {}).forEach(([k, v]) => {
      if (v === '' || v === null || v === undefined || v === 'any') return;
      params[k] = Array.isArray(v) ? v.join(',') : v;
    });
    return params;
  }
  async function loadQueues() {
    const r = await api('/api/settings/triage_queues');
    T.queues = r.status === 200 ? r.body : [];
    if (!T.selectedId || !T.queues.some((q) => q.id === T.selectedId)) {
      let saved = null;
      try {
        saved = localStorage.getItem('stabbur_triage_queue_id')
          || (localStorage.getItem('stabbur_triage_origin') ? `builtin:${localStorage.getItem('stabbur_triage_origin')}` : null);
      } catch { /* ignore */ }
      T.selectedId = T.queues.some((q) => q.id === saved) ? saved : (T.queues[0] || {}).id || null;
    }
  }
  async function refreshQueueCounts() {
    await Promise.all(T.queues.map(async (q) => {
      const r = await api(`/api/notes/authoring${qs({ ...queueParams(q), limit: 1 })}`);
      if (r.status === 200 && typeof r.body.total === 'number') T.counts[q.id] = r.body.total;
    }));
    scheduleRender();
  }
  // The belt is a queue the operator works to the end, so every page is
  // fetched; the backstop is reported, never silent.
  async function loadQueue() {
    T.loading = true; E = null; S.sheet = null;
    render();
    const queue = activeQueue();
    const collected = []; let total = 0; let ok = true; let truncated = false;
    if (queue) {
      const base = queueParams(queue);
      for (let offset = 0; offset < TRIAGE_QUEUE_MAX; offset += TRIAGE_QUEUE_PAGE) {
        const r = await api(`/api/notes/authoring${qs({ ...base, offset })}`);
        if (r.status !== 200) { ok = false; toast(errMsg(r, 'Could not load the queue')); break; }
        collected.push(...(r.body.notes || []));
        total = r.body.total || 0;
        if (collected.length >= total || !(r.body.notes || []).length) break;
        if (offset + TRIAGE_QUEUE_PAGE >= TRIAGE_QUEUE_MAX) truncated = true;
      }
    }
    T.queue = ok ? collected : [];
    T.index = 0; T.history = []; T.truncated = truncated; T.loading = false;
    if (queue && ok && !queue.adhoc) T.counts[queue.id] = total || T.queue.length;
    if (truncated) toast(`This queue has more than ${TRIAGE_QUEUE_MAX} notes — only the first ${TRIAGE_QUEUE_MAX} are on the belt`);
    await showTriageNote();
  }
  // `opts.prefill === false` is Previous (design D8): a note reached by
  // going back has already been reviewed, so the automatic setting does not
  // re-run providers over it. The Prefill control still works by hand.
  async function showTriageNote(opts = {}) {
    stopAudio();
    if (T.index >= T.queue.length) { E = null; render(); return; }
    const note = T.queue[T.index];
    // The lemma lands inside newEditor, before any provider is asked — the
    // inflections walk queries on it (design D2).
    newEditor('triage', note);
    render();
    loadSimilar();
    // stabbur-senses-model SM15: Triage's "Prefill on open".
    if (opts.prefill !== false && ((settings().prefill || {}).on_open || {}).triage !== false) prefill(false, true);
  }
  const autosaveOnNavigate = () => (settings().triage_navigate_save || 'autosave') !== 'manual';
  async function saveTriage() {
    if (!E || !E.id) return null;
    const r = await api(`/api/notes/${E.id}`, jsonReq('PATCH', payload(E.f, false)));
    if (r.status !== 200) { toast(errMsg(r, 'Could not save')); return null; }
    T.queue[T.index] = r.body;
    return r.body;
  }
  async function triageAction(fn) {
    if (T.busy || !E) return;
    T.busy = true;
    try { await fn(); } catch (err) { console.error(err); toast(err.message); } finally { T.busy = false; }
  }
  const tActions = {
    async ready() {
      const p = payload(E.f, false); p.status = 'ready';
      const r = await api(`/api/notes/${E.id}`, jsonReq('PATCH', p));
      if (r.status !== 200) { toast(errMsg(r, 'Could not save')); return; }
      const text = E.f.text;
      T.queue[T.index] = r.body;
      T.history.push({ type: 'accept', index: T.index, noteId: E.id });
      T.index += 1;
      await showTriageNote();
      toast(`“${text}” is ready`);
    },
    async skip() {
      if (autosaveOnNavigate() && !(await saveTriage())) return;
      T.history.push({ type: 'skip', index: T.index });
      T.index += 1;
      await showTriageNote();
      toast('Skipped');
    },
    async back() {
      const saved = autosaveOnNavigate() ? await saveTriage() : E.stored;
      if (!saved) return;
      T.history.push({ type: 'sendback', index: T.index, noteId: E.id });
      T.queue.splice(T.index, 1);
      T.queue.push(saved);
      await showTriageNote();
      toast('Sent to the back of the queue');
    },
    async save() {
      const saved = await saveTriage();
      if (saved) { rebase(saved); render(); toast('Saved'); }
    },
    // Everything `ready` does to the NOTE, and nothing it does to the
    // queue: the operator stays on this card (operator, 2026-11-23 —
    // "sometimes i just want to save and mark ready, not go to the next
    // note").
    async readyHere() {
      if (!E || !E.id) return;
      const body = payload(E.f, false); body.status = 'ready';
      const r = await api(`/api/notes/${E.id}`, jsonReq('PATCH', body));
      if (r.status !== 200) { toast(errMsg(r, 'Could not save')); return; }
      T.queue[T.index] = r.body;
      rebase(r.body);
      render();
      toast(`Saved — “${r.body.text}” is ready`);
    },
    async del() {
      const id = E.id; const text = E.f.text;
      const r = await api(`/api/notes/${id}`, { method: 'DELETE' });
      if (r.status !== 204 && r.status !== 200) { toast(errMsg(r, 'Delete failed')); return; }
      dropFromQueue([id]);
      await showTriageNote();
      toast(`Deleted “${text}”`);
    },
    async dup() {
      const saved = isDirty() ? await saveTriage() : E.stored;
      if (!saved) return;
      const r = await api(`/api/notes/${saved.id}/duplicate`, { method: 'POST' });
      if (r.status !== 201) { toast(errMsg(r, 'Could not duplicate')); return; }
      S.copyOf[r.body.id] = saved.text;
      T.queue.splice(T.index + 1, 0, r.body);
      rebase(saved);
      render();
      toast('Duplicated — the copy is next in the queue');
    },
  };
  // Reverses the most recent accept / skip / send-to-back (delete is not
  // undoable). The card being left is autosaved first when the setting says so.
  async function goPrevious() {
    const entry = T.history.pop();
    if (!entry) { toast('Nothing to go back to'); return; }
    if (E && autosaveOnNavigate()) await saveTriage();
    if (entry.type === 'sendback') {
      const idx = T.queue.findIndex((n) => n.id === entry.noteId);
      if (idx !== -1) { const [n] = T.queue.splice(idx, 1); T.queue.splice(entry.index, 0, n); }
    } else if (entry.type === 'accept') {
      const r = await api(`/api/notes/${entry.noteId}`, jsonReq('PATCH', { status: 'draft' }));
      if (r.status === 200) { const idx = T.queue.findIndex((n) => n.id === entry.noteId); if (idx !== -1) T.queue[idx] = r.body; }
      T.index = entry.index;
    } else {
      T.index = entry.index;
    }
    T.index = Math.min(T.index, Math.max(0, T.queue.length - 1));
    await showTriageNote({ prefill: false });
    toast('Back to previous');
  }
  // The merge 404 fix (D10): a note that no longer exists leaves the
  // in-memory queue, and so does any history entry that points at it.
  function dropFromQueue(ids) {
    ids.forEach((id) => {
      const idx = T.queue.findIndex((n) => n.id === id);
      if (idx === -1) return;
      T.queue.splice(idx, 1);
      if (idx < T.index) T.index -= 1;
      T.history = T.history.filter((h) => h.noteId !== id).map((h) => (h.index > idx ? { ...h, index: h.index - 1 } : h));
    });
  }
  async function saveQueueFromSheet() {
    const qe = S.sheet.qe;
    if (!qe.name.trim()) { toast('A queue needs a name'); return; }
    const filters = {};
    Object.entries(qe.filters).forEach(([k, v]) => { if (v !== '' && v !== null && v !== undefined) filters[k] = v; });
    const body = { name: qe.name.trim(), filters, sort: qe.sort };
    const r = qe.isNew ? await api('/api/settings/triage_queues', jsonReq('POST', body)) : await api(`/api/settings/triage_queues/${qe.id}`, jsonReq('PATCH', body));
    if (r.status !== 200 && r.status !== 201) { toast(errMsg(r, 'Could not save the queue')); return; }
    T.queues = r.body; T.adhoc = null;
    if (qe.isNew) { const saved = r.body.filter((q) => !q.builtin).slice(-1)[0]; if (saved) T.selectedId = saved.id; }
    try { localStorage.setItem('stabbur_triage_queue_id', T.selectedId); } catch { /* ignore */ }
    S.sheet = null;
    await loadQueue();
    refreshQueueCounts();
    toast('Queue saved');
  }

  /* ------------------------------------------------------ note actions -- */
  async function saveNote() {
    if (!isDirty()) { toast('Saved'); return; }
    const r = await api(`/api/notes/${E.id}`, jsonReq('PATCH', payload(E.f, true)));
    if (r.status !== 200) { toast(errMsg(r, 'Could not save')); return; }
    rebase(r.body);
    render();
    toast('Saved');
  }
  async function duplicateNote() {
    if (isDirty()) {
      const r = await api(`/api/notes/${E.id}`, jsonReq('PATCH', payload(E.f, true)));
      if (r.status !== 200) { toast(errMsg(r, 'Could not save before duplicating')); return; }
      rebase(r.body);
    }
    const r = await api(`/api/notes/${E.id}/duplicate`, { method: 'POST' });
    if (r.status !== 201) { toast(errMsg(r, 'Could not duplicate')); return; }
    S.copyOf[r.body.id] = E.f.text;
    S.pendingToast = 'Duplicated — opened copy';
    location.hash = `#/notes/${r.body.id}`;
  }
  async function deleteNote() {
    const text = E.f.text;
    const r = await api(`/api/notes/${E.id}`, { method: 'DELETE' });
    if (r.status !== 204 && r.status !== 200) { toast(errMsg(r, 'Delete failed')); return; }
    S.pendingToast = `Deleted “${text}”`;
    location.hash = '#/notes';
  }
  async function createNote(status) {
    const p = payload(E.f, false);
    p.status = status;
    const r = await api('/api/notes', jsonReq('POST', p));
    if (r.status !== 201) { toast(errMsg(r, 'Could not create the note')); return; }
    S.pendingToast = status === 'ready' ? 'Saved as ready' : 'Saved as draft';
    location.hash = `#/notes/${r.body.id}`;
  }
  // One request shape for every merge sheet (see routes/notes.py's block
  // comment): the survivor absorbs the merged-away note; a READY merged-away
  // note is refilled from the picked draft instead of deleted (design D2).
  async function runMerge() {
    const sh = S.sheet;
    if (!sh || sh.busy) return;
    const md = mergeModel(sh);
    if (!md) return;
    const ci = commitInfo(sh, md);
    if (ci.disabled) return;
    const take = {};
    ci.chosen.forEach(([k]) => TAKE_FIELDS[k].forEach((field) => { take[field] = md.awayId; }));
    const body = { survivor_id: md.keepId, absorbed_ids: [md.awayId], take };
    const editorSide = sh.src !== 'group' && !!E;
    if (editorSide && md.keepId === E.id) body.survivor_values = payload(E.f, E.ctx === 'note');
    if (editorSide && md.awayId === E.id) body.absorbed_values = { [E.id]: payload(E.f, E.ctx === 'note') };
    if (md.awayReady) body.refill = { [md.awayId]: ci.C.id };
    sh.busy = true; sh.confirm = false; render();
    const r = await api('/api/notes/merge', jsonReq('POST', body));
    if (S.sheet !== sh) return;
    sh.busy = false;
    if (r.status !== 200) { render(); toast(errMsg(r, 'Merge failed')); return; }
    const deleted = r.body.deleted_ids || body.absorbed_ids;
    const n = ci.cnt;
    const refillMsg = md.awayReady ? `Merged into “${md.keep.text}” · “${md.away.text}” refilled from “${ci.C.text}”` : '';
    if (sh.src === 'group') {
      afterGroupMerge(sh, md, r.body, refillMsg || `Merged — “${md.keep.text}” kept, “${md.away.text}” deleted`);
      return;
    }
    S.sheet = null;
    if (md.keepId === E.id) {
      if (E.ctx === 'triage') { T.queue[T.index] = r.body; dropFromQueue(deleted); }
      rebase(r.body);
      E.sim = E.sim.filter((m) => m.id !== md.awayId);
      render();
      loadSimilar();
      toast(refillMsg || `Merged ${n} field${n === 1 ? '' : 's'} · “${md.away.text}” removed`);
      return;
    }
    if (md.awayReady) {
      // The open note was REFILLED: it stays (same id), holding the draft's
      // content now — so it is re-read and shown, not navigated away from.
      const fresh = await api(`/api/notes/${E.id}`);
      if (E.ctx === 'triage') {
        const si = T.queue.findIndex((x) => x.id === r.body.id);
        if (si !== -1) T.queue[si] = r.body;
        if (fresh.status === 200) T.queue[T.index] = fresh.body;
        dropFromQueue(deleted);
      }
      if (fresh.status === 200) rebase(fresh.body);
      E.sim = [];
      render();
      loadSimilar();
      toast(refillMsg);
      return;
    }
    if (E.ctx === 'triage') {
      // The survivor may be further along the belt: its queue entry must be
      // the merged row, or reaching it would show (and a verdict would save
      // back) the pre-merge copy, silently undoing the merge.
      const si = T.queue.findIndex((x) => x.id === r.body.id);
      if (si !== -1) T.queue[si] = r.body;
      dropFromQueue(deleted);
      await showTriageNote();
      toast(`Merged into “${md.keep.text}” · this note removed`);
      return;
    }
    S.pendingToast = `Merged into “${md.keep.text}” · opened it`;
    location.hash = `#/notes/${md.keepId}`;
  }
  // Design D3: a group shrinks one pairwise merge at a time. The merged-away
  // member leaves the sheet (deleted, or refilled with other content); the
  // sheet stays open on the next one until a single note is left.
  function afterGroupMerge(sh, md, survivor, msg) {
    sh.notes[md.keepId] = survivor;
    sh.ids = sh.ids.filter((id) => id !== md.awayId);
    sh.rf = null;
    if (sh.ids.length >= 2) { sh.away = pickAway(sh, sh.keep); retake(sh); } else S.sheet = null;
    render();
    toast(msg);
    fetchDups();
  }

  /* ---------------------------------------------------- duplicates page -- */
  async function fetchDups() {
    const seq = ++D.seq;
    const r = await api('/api/notes/duplicates');
    if (seq !== D.seq) return;
    if (r.status === 200) {
      D.groups = r.body.groups || []; D.groupCount = r.body.group_count || 0; D.readyCount = r.body.ready_group_count || 0; D.error = null;
    } else { D.groups = D.groups || []; D.error = errMsg(r, 'Could not load duplicates'); }
    scheduleRender();
  }
  const shortDate = (iso) => (iso ? new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' }) : '');
  function dupPage() {
    const d = S.vp === 'desktop';
    const gc = D.groupCount; const rc = D.readyCount;
    const head = `<div class="ph"><h1>Duplicates</h1><span class="n">${D.groups === null ? '' : `${gc} group${gc === 1 ? '' : 's'}${gc ? ` · ${rc} with 2+ ready` : ''}`}</span></div>
      <p class="dhint">Notes of the same type whose text is the same once case, <i>å</i>, articles and <i>seg</i> are ignored — or where one is a form in the other's inflections.</p>`;
    if (D.groups === null) return `<div class="wrap">${head}<div class="loading">Loading…</div></div>`;
    if (D.error && !D.groups.length) return `<div class="wrap">${head}<div class="nores">${esc(D.error)}</div></div>`;
    if (!D.groups.length) return `<div class="wrap">${head}<div class="done-state"><h2>No duplicates found.</h2><p>Every note's text is unique within its type.</p><a class="btn-s" href="#/notes">Back to notes</a></div></div>`;
    const ready = D.groups.filter((g) => g.ready_count >= 2); const drafts = D.groups.filter((g) => g.ready_count < 2);
    const dash = '<span style="color:var(--faint)">—</span>';
    const card = (g) => {
      const gi = D.groups.indexOf(g);
      const notes = g.notes;
      const trs = (o) => (o.translations || []).map((t) => t.text).join(', ');
      const rows = d
        ? `<div class="tblw"><table class="tbl"><thead><tr><th>Text</th><th>Status</th><th>Part of speech</th><th>Translations</th><th>Audio</th><th>IPA</th><th>Updated</th><th></th></tr></thead><tbody>${notes.map((o) => `<tr><td>${esc(o.text)}</td><td><span class="st ${o.status}">${o.status}</span></td><td>${o.pos ? esc(o.pos) : dash}</td><td class="tr">${esc(trs(o))}</td><td style="color:var(--faint)">${o.audio_blob ? `<span title="has audio" style="color:var(--ink-2)">${ic('snd', 's')}</span>` : '—'}</td><td class="ipa">${o.transcription ? `/${esc(o.transcription)}/` : '<span style="color:var(--faint);font-family:var(--f-ui);font-size:14px">—</span>'}</td><td class="num">${esc(shortDate(o.updated_at))}</td><td class="op"><a class="lnk" href="#/notes/${esc(o.id)}" target="_blank" rel="noopener">${ic('ext')} Open</a></td></tr>`).join('')}</tbody></table></div>`
        : notes.map((o) => `<div class="drow"><div class="v"><div class="l1"><b>${esc(o.text)}</b><span class="st ${o.status}">${o.status}</span><span class="ngl"><span class="${o.audio_blob ? '' : 'off'}" title="${o.audio_blob ? 'has audio' : 'no audio'}">${ic('snd')}</span></span></div>
          <div class="l2">${[o.pos ? esc(o.pos.slice(0, 5)) : '', esc(trs(o)), o.transcription ? `<span class="ipa">/${esc(o.transcription)}/</span>` : '', esc(shortDate(o.updated_at))].filter(Boolean).join(' · ')}</div></div>
          <a class="ob" href="#/notes/${esc(o.id)}" target="_blank" rel="noopener" aria-label="Open ${esc(o.text)}">${ic('ext')}</a></div>`).join('');
      return `<div class="dg"><div class="dgh"><span class="key">${esc(g.key)}</span><span class="ty">${esc(g.type)}</span><span class="cnt">${g.note_count} notes · ${g.ready_count} ready</span><span class="sp"></span><button class="btn-s" data-act="gmerge" data-v="${gi}">${ic('merge')} Merge…</button></div>${rows}</div>`;
    };
    return `<div class="wrap">${head}
      <div class="dsec">Ready duplicates <span class="c">${ready.length}</span></div>${ready.map(card).join('')}
      <div class="dsec">With drafts <span class="c">${drafts.length}</span></div>${drafts.map(card).join('')}<div style="height:40px"></div></div>`;
  }

  /* ------------------------------------------------------ page entries -- */
  async function enterTriage() {
    T.loading = true; E = null;
    render();
    await Promise.all([loadQueues(), S.settings ? null : loadSettings(), loadRules()]);
    if (S.page !== 'triage') return;
    await loadQueue();
    refreshQueueCounts();
  }
  async function enterNote(id) {
    E = null; S.notFound = false;
    render();
    const [r] = await Promise.all([api(`/api/notes/${id}`), loadRules(), S.settings ? null : loadSettings()]);
    if (S.page !== 'note' || S.id !== id) return;
    if (r.status !== 200 || r.body.deleted_at) { S.notFound = true; render(); return; }
    newEditor('note', r.body);
    render({ top: true });
    loadSimilar();
    // SM15: the Note editor's own "Prefill on open".
    if (((settings().prefill || {}).on_open || {}).editor === true) prefill(false, true);
  }
  async function enterNew() {
    await Promise.all([loadRules(), S.settings ? null : loadSettings()]);
    if (S.page !== 'new') return;
    newEditor('new', { type: 'word', source_lang: 'no', status: 'draft' });
    E.simLoaded = true;
    render({ top: true });
  }
  async function enterNotes() {
    N.offset = Math.min(N.offset, N.offset);
    render();
    fetchNotes();
    const r = await api('/api/notes/authoring?limit=1');
    if (r.status === 200) { N.all = r.body.total; scheduleRender(); }
  }
  async function enterDups() {
    D.groups = null;
    render();
    await fetchDups();
  }
  async function enterSettings() {
    SAVE.st = {};
    render();
    await loadSettings();
    render();
  }
  async function enterGrammar(id) {
    G.edit = false; G.isNew = false; G.rule = null;
    if (!id) {
      G.list = null; render();
      const r = await api('/api/grammar_rules?sort=title_asc');
      G.list = r.status === 200 ? r.body : [];
      render();
      return;
    }
    if (id === 'new') {
      G.isNew = true; G.edit = true; G.title = ''; G.html = ''; G.used = [];
      render({ top: true });
      return;
    }
    G.loading = true; render();
    const [r, u] = await Promise.all([api(`/api/grammar_rules/${id}`), api(`/api/notes/authoring${qs({ grammar_rule_id: id, limit: 200 })}`)]);
    G.loading = false;
    if (S.page !== 'grammar' || S.id !== id) return;
    if (r.status === 200) { G.rule = r.body; G.title = r.body.title; G.html = r.body.html; }
    G.used = u.status === 200 ? u.body.notes || [] : [];
    render({ top: true });
  }
  async function saveRule() {
    if (!G.title.trim() || !G.html.trim()) { toast('A rule needs a title and an explanation'); return; }
    if (G.isNew) {
      const r = await api('/api/grammar_rules', jsonReq('POST', { title: G.title.trim(), html: G.html }));
      if (r.status !== 201) { toast(errMsg(r, 'Could not create the rule')); return; }
      S.rules = null;
      S.pendingToast = 'Rule created';
      location.hash = `#/grammar/${r.body.id}`;
      return;
    }
    const r = await api(`/api/grammar_rules/${G.rule.id}`, jsonReq('PATCH', { title: G.title.trim(), html: G.html }));
    if (r.status !== 200) { toast(errMsg(r, 'Could not save the rule')); return; }
    G.rule = r.body; G.title = r.body.title; G.html = r.body.html;
    S.rules = null;
    render();
    toast('Rule saved');
  }
  async function deleteRule() {
    const r = await api(`/api/grammar_rules/${G.rule.id}`, { method: 'DELETE' });
    if (r.status !== 204) { toast(r.status === 409 ? `${r.body.reference_count} note(s) still use this rule` : errMsg(r, 'Delete failed')); return; }
    S.rules = null;
    S.pendingToast = 'Rule deleted';
    location.hash = '#/grammar';
  }

  function parseHash() {
    const parts = location.hash.replace(/^#\/?/, '').split('/').filter(Boolean);
    if (!parts.length) return { page: 'notes' };
    if (parts[0] === 'notes' && parts[1]) return { page: 'note', id: decodeURIComponent(parts[1]) };
    if (parts[0] === 'new-note') return { page: 'new' };
    if (parts[0] === 'new-grammar') return { page: 'grammar', id: 'new' };
    if (parts[0] === 'grammar') return { page: 'grammar', id: parts[1] || null };
    if (['triage', 'notes', 'dups', 'settings'].includes(parts[0])) return { page: parts[0] };
    return { page: 'notes' };
  }
  async function router() {
    const r = parseHash();
    stopAudio();
    S.page = r.page; S.id = r.id || null;
    S.sheet = null; S.menu = null; S.confirm = null; S.pick = null; S.tab = 'word'; S.dpop = false; S.sact = null; S.spop = null;
    if (!editorCtx()) E = null;
    if (S.pendingToast) { toast(S.pendingToast); S.pendingToast = null; }
    render({ top: true });
    try {
      if (r.page === 'triage') await enterTriage();
      else if (r.page === 'note') await enterNote(r.id);
      else if (r.page === 'new') await enterNew();
      else if (r.page === 'notes') await enterNotes();
      else if (r.page === 'settings') await enterSettings();
      else if (r.page === 'dups') await enterDups();
      else await enterGrammar(r.id);
    } catch (err) {
      console.error(err);
      toast(`Something went wrong: ${err.message}`);
    }
  }
  const go = (v) => { location.hash = `#/${v === 'new' ? 'new-note' : v}`; };

  /* --------------------------------------------------- pointer binding -- */
  function bindWave() {
    const w = app.querySelector('#wv');
    if (!w || !E || !E.f.audio_blob) return;
    let h = null;
    const frac = (e) => { const r = w.getBoundingClientRect(); return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)); };
    const move = (e) => {
      if (!h) return;
      const s = selection();
      if (!s.dur) return;
      let { a, b } = s;
      const fr = frac(e);
      if (h === 'a') a = Math.min(fr, b - 0.05); else b = Math.max(fr, a + 0.05);
      a = Math.max(0, a); b = Math.min(1, b);
      E.f.audio_sel_ms = [Math.round(a * s.dur * 1000), Math.round(b * s.dur * 1000)];
      const ns = selection();
      w.innerHTML = wave(ns);
      const rg = app.querySelector('#arng'); if (rg) rg.textContent = msRange(ns);
      afterEdit();
    };
    w.addEventListener('pointerdown', (e) => {
      const s = selection();
      if (!s.dur) return;
      const fr = frac(e);
      h = Math.abs(fr - s.a) < Math.abs(fr - s.b) ? 'a' : 'b';
      w.setPointerCapture(e.pointerId);
      move(e);
    });
    w.addEventListener('pointermove', move);
    w.addEventListener('pointerup', () => { h = null; });
  }
  function playSelection() {
    if (!E || !E.f.audio_blob) return;
    if (S.playKey === 'sel') { stopAudio(); render(); return; }
    stopAudio();
    const s = selection();
    PLAYER.src = blobUrl(E.f.audio_blob);
    const start = s.dur ? s.a * s.dur : 0; const end = s.dur ? s.b * s.dur : Infinity;
    S.playKey = 'sel';
    const startPlay = () => {
      PLAYER.currentTime = start;
      PLAYER.play().catch(() => { S.playKey = null; render(); toast('Could not play the audio'); });
      const step = () => {
        const p = app.querySelector('#phd');
        if (S.playKey !== 'sel') return;
        const t = PLAYER.currentTime;
        if (p && s.dur) p.setAttribute('x', (t / s.dur) * 640 - 1);
        if (t >= end || PLAYER.ended) { stopAudio(); render(); return; }
        playRaf = requestAnimationFrame(step);
      };
      playRaf = requestAnimationFrame(step);
    };
    if (PLAYER.readyState >= 1) startPlay(); else PLAYER.addEventListener('loadedmetadata', startPlay, { once: true });
    render();
  }
  // Provider order: drag by mouse or touch on the handle, or move with the
  // arrow keys when the handle has focus. Every change is saved.
  //
  // WHY THE DRAG LISTENERS ARE ON `document`, BOUND ONCE. The old code
  // captured the pointer on the handle and listened for pointermove/pointerup
  // ON THE HANDLE. Confirmed in a browser, 2026-11-23, by logging the handle's
  // own events through one drag:
  //
  //   pointerdown -> gotpointercapture -> pointermove -> lostpointercapture
  //
  // and then nothing. The first `ul.insertBefore(li, …)` MOVES the handle in
  // the DOM (a move is a remove plus an insert), and removing the capturing
  // element releases pointer capture. So after the very first reorder the
  // handle stopped receiving pointermove, and `pointerup` never reached it at
  // all — which is why nothing was saved and the list snapped back. Listening
  // on `document` makes the handle's own position irrelevant.
  const listOrder = (ul) => [...ul.children].map((li) => li.dataset.p).join();
  const renumberList = (ul) => [...ul.children].forEach((li, i) => { li.querySelector('.o').textContent = i + 1; });
  function saveProviderList(ul) {
    const kind = ul.dataset.kind;
    const items = [...ul.children];
    const order = items.map((li) => li.dataset.p);
    const disabled = items.filter((li) => li.classList.contains('off')).map((li) => li.dataset.p);
    // Optimistic: the page already shows this order, so S.settings is made
    // to agree with it before the request goes out. `primary` is derived the
    // same way the server derives it — the first enabled provider.
    const apply = () => {
      const s = settings();
      const prov = { ...(s.providers || {}) };
      prov[kind] = { ...(prov[kind] || {}), order, disabled, primary: order.find((pr) => !disabled.includes(pr)) || null };
      S.settings = { ...s, providers: prov };
    };
    return saveSettings(kind, apply, { providers: { [kind]: { order, disabled } } });
  }
  let DRAG = null;
  document.addEventListener('pointerdown', (e) => {
    const h = e.target && e.target.closest ? e.target.closest('.plist .h') : null;
    if (!h || e.button > 0) return;
    e.preventDefault();
    const li = h.parentElement; const ul = li.parentElement;
    DRAG = { li, ul, id: e.pointerId, before: listOrder(ul) };
    li.classList.add('drag');
    try { h.setPointerCapture(e.pointerId); } catch { /* not required: we listen on document */ }
    h.focus({ preventScroll: true });
  });
  document.addEventListener('pointermove', (e) => {
    if (!DRAG || e.pointerId !== DRAG.id) return;
    const items = [...DRAG.ul.children]; const i = items.indexOf(DRAG.li);
    const prev = items[i - 1]; const next = items[i + 1]; const y = e.clientY;
    if (prev) {
      const r = prev.getBoundingClientRect();
      if (y < r.top + r.height / 2) { DRAG.ul.insertBefore(prev, DRAG.li.nextElementSibling); renumberList(DRAG.ul); return; }
    }
    if (next) {
      const r = next.getBoundingClientRect();
      if (y > r.top + r.height / 2) { DRAG.ul.insertBefore(next, DRAG.li); renumberList(DRAG.ul); }
    }
  });
  function endDrag(e) {
    if (!DRAG || (e && e.pointerId !== undefined && e.pointerId !== DRAG.id)) return;
    const { li, ul, before } = DRAG;
    DRAG = null;
    li.classList.remove('drag');
    S.refocusHandle = `${ul.dataset.kind}:${li.dataset.p}`;
    if (listOrder(ul) !== before) saveProviderList(ul);
  }
  document.addEventListener('pointerup', endDrag);
  document.addEventListener('pointercancel', endDrag);
  function bindDrag() {
    app.querySelectorAll('.plist').forEach((ul) => {
      const renumber = () => renumberList(ul);
      ul.querySelectorAll('.h').forEach((h) => {
        const li = h.parentElement;
        h.addEventListener('keydown', (e) => {
          if (e.key === 'ArrowUp' && li.previousElementSibling) { ul.insertBefore(li, li.previousElementSibling); }
          else if (e.key === 'ArrowDown' && li.nextElementSibling) { ul.insertBefore(li.nextElementSibling, li); }
          else return;
          e.preventDefault();
          renumber();
          h.focus();
          S.refocusHandle = `${ul.dataset.kind}:${li.dataset.p}`;
          saveProviderList(ul);
        });
      });
    });
    if (S.refocusHandle) {
      // Split on the LAST colon: a kind key can contain one of its own
      // ("translations:en"), which an unlimited split would tear in half.
      const cut = S.refocusHandle.lastIndexOf(':');
      const kind = S.refocusHandle.slice(0, cut); const p = S.refocusHandle.slice(cut + 1);
      const h = app.querySelector(`.plist[data-kind="${CSS.escape(kind)}"] li[data-p="${CSS.escape(p)}"] .h`);
      if (h && document.activeElement !== h) h.focus({ preventScroll: true });
    }
  }

  /* ------------------------------------- senses drag and drop (desktop) -- */
  // SM20, as the senses mockup: a suggestion dropped ON a sense merges, in
  // a GAP adds; senses reorder; a language line dragged out splits; an
  // example moves between senses and the Unsorted tray. Phone has no drag
  // (the ⋯ menus and the action sheet do the same).
  let SDR = null; let sOver = null;
  function sDropOk(d, z) {
    const cut = z.indexOf(':'); const zk = cut < 0 ? z : z.slice(0, cut); const zv = cut < 0 ? '' : z.slice(cut + 1);
    if (d.kind === 'sug') return zk === 'card' || zk === 'gap';
    if (d.kind === 'card') return zk === 'gap';
    if (d.kind === 'line') return (zk === 'card' && zv !== d.a) || zk === 'gap';
    if (d.kind === 'ex') return (zk === 'card' && zv !== d.a) || zk === 'gap' || (zk === 'tray' && d.a !== 'tray');
    return false;
  }
  const sHint = (d, id) => { const n = circ(sIdx(id) + 1); return d.kind === 'sug' ? `Merge into ${n}` : d.kind === 'line' ? `${d.b.toUpperCase()} → ${n}` : `→ ${n}`; };
  function sEndDrag() {
    const pend = SDR && SDR.pend;
    SDR = null; sOver = null;
    delete app.dataset.drag;
    if (pend) scheduleRender();
  }
  app.addEventListener('dragstart', (e) => {
    const t = e.target.closest && e.target.closest('[data-dg]');
    if (!t || !E) return;
    const [kind, a, b] = t.dataset.dg.split(':');
    SDR = { kind, a, b };
    S.sact = null; S.spop = null;
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', t.dataset.dg);
    const img = kind === 'card' ? t.closest('.sn') : kind === 'line' ? t.closest('.tl') : kind === 'ex' ? t.closest('.ex2') : t;
    if (img && img !== t) e.dataTransfer.setDragImage(img, 14, 14);
    setTimeout(() => { if (!SDR) return; app.dataset.drag = kind; if (img) img.classList.add('dragsrc'); }, 0);
  });
  app.addEventListener('dragover', (e) => {
    if (!SDR) return;
    const z = e.target.closest && e.target.closest('[data-drop]');
    if (!z || !sDropOk(SDR, z.dataset.drop)) { if (sOver) { sOver.classList.remove('over'); sOver = null; } return; }
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    if (sOver !== z) {
      if (sOver) sOver.classList.remove('over');
      sOver = z; z.classList.add('over');
      if (z.dataset.drop.startsWith('card:')) z.dataset.hint = sHint(SDR, z.dataset.drop.slice(5));
    }
  });
  app.addEventListener('drop', (e) => {
    if (!SDR) return;
    const z = e.target.closest && e.target.closest('[data-drop]');
    if (!z || !sDropOk(SDR, z.dataset.drop)) return;
    e.preventDefault();
    const d = SDR;
    sEndDrag();
    sPerform(d, z.dataset.drop);
    render();
  });
  app.addEventListener('dragend', () => { if (!SDR) return; sEndDrag(); render(); });

  /* ------------------------------------------------------------ events -- */
  async function openSuggest(kind) {
    S.sheet = { kind, anim: true }; S.pick = null; S.menu = null;
    const st = E.cands[kind];
    const q = defaultQuery(kind);
    if (!st || !st.fetched || (st.q !== q && !st.edited)) {
      if (st) { st.pq = {}; st.pc = {}; st.pqOpen = {}; }
      if (kind === 'definitions' && st && st.q !== q) E.sx.used = {};
      fetchKind(kind, { q });
    }
    render();
  }
  async function runReuse() {
    const R = S.sheet.reuse || (S.sheet.reuse = { q: '' });
    if (!R.q.trim()) { R.rows = null; render(); return; }
    R.loading = true; render();
    const r = await api(`/api/notes/authoring${qs({ q: R.q.trim(), audio_blob_presence: 'has', limit: 20, sort: 'updated_desc' })}`);
    if (!S.sheet || S.sheet.reuse !== R) return;
    R.loading = false;
    R.rows = r.status === 200 ? (r.body.notes || []).filter((n) => !E || n.id !== E.id) : [];
    render();
  }
  // One upload path, used by the Upload file control and by a file dropped
  // onto the editor (design D5). A dropped recording replaces the current
  // one exactly as an upload does.
  const AUDIO_EXT = /\.(mp3|m4a|aac|ogg|oga|opus|wav|flac|webm|weba|mp4|3gp|amr)$/i;
  const isAudioFile = (f) => !!f && (/^audio\//i.test(f.type || '') || AUDIO_EXT.test(f.name || ''));
  async function uploadAudioFile(file) {
    if (!file || !E) return false;
    if (!isAudioFile(file)) { toast(`“${file.name}” is not an audio file`); return false; }
    const form = new FormData();
    form.append('audio', file);
    const e0 = E;
    toast(`Uploading ${file.name}…`);
    let r;
    try {
      const resp = await fetch(`${API_BASE}/blobs`, { method: 'POST', body: form });
      r = { status: resp.status, body: await resp.json().catch(() => ({})) };
    } catch (err) { r = { status: 0, body: { error: err.message } }; }
    if (E !== e0) return false;
    if (r.status !== 200 || !r.body.sha256) { toast(errMsg(r, 'Upload failed')); return false; }
    setAudio(r.body.sha256, `upload · ${file.name}`, 'upload');
    S.sheet = null;
    render();
    toast(`Uploaded ${file.name}`);
    return true;
  }

  // The drag counter, not a boolean: dragenter/dragleave fire for every
  // child the pointer crosses, and a boolean flickers the overlay off the
  // moment the pointer enters a field inside it.
  let dragDepth = 0;
  const dragHasFiles = (e) => !!(e.dataTransfer && [...(e.dataTransfer.types || [])].includes('Files'));
  function setDropOverlay(on) {
    const el = app.querySelector('.dropz');
    if (on === !!el) return;
    if (!on) { el.remove(); return; }
    const d = document.createElement('div');
    d.className = 'dropz';
    d.innerHTML = `<div class="dropzi">${ic('snd')}<b>Drop an audio file</b><small>it replaces this note's recording</small></div>`;
    app.appendChild(d);
  }
  document.addEventListener('dragenter', (e) => {
    if (!E || !dragHasFiles(e)) return;
    dragDepth += 1;
    setDropOverlay(true);
  });
  document.addEventListener('dragover', (e) => {
    if (!E || !dragHasFiles(e)) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'copy';
    // A render during the drag (an in-flight lookup answering, say)
    // replaces #app's contents and takes the overlay with it. dragover
    // keeps firing, so it is the one place that can put it back.
    if (dragDepth) setDropOverlay(true);
  });
  document.addEventListener('dragleave', (e) => {
    if (!E || !dragHasFiles(e)) return;
    dragDepth = Math.max(0, dragDepth - 1);
    if (!dragDepth) setDropOverlay(false);
  });
  document.addEventListener('drop', (e) => {
    if (!E || !dragHasFiles(e)) return;
    e.preventDefault();
    dragDepth = 0;
    setDropOverlay(false);
    const file = (e.dataTransfer.files || [])[0];
    if (file) uploadAudioFile(file);
  });

  // Temporary visible logging (operator feedback: captures were slow with
  // no insight into why — this polling loop is what shows the operator
  // what yt-dlp is actually doing instead of a bare "Fetching…" spinner).
  // Polls the shared progress log while a capture is in flight; stops the
  // moment clipCapture's own await resolves (clearInterval in the finally
  // below), so there's never a stray poll outliving its capture.
  function pollClipLog() {
    return setInterval(async () => {
      const r = await api('/api/enrich/manual-link/progress');
      if (r.status === 200 && r.body && typeof r.body.log === 'string') {
        S.clipLog = r.body.log;
        render();
      }
    }, 700);
  }

  async function clipCapture() {
    if (!E || S.clipBusy) return;
    let text;
    try {
      if (!navigator.clipboard || !navigator.clipboard.readText) throw new Error('unsupported');
      text = await navigator.clipboard.readText();
    } catch {
      toast('Can’t read the clipboard — allow clipboard access, or use Upload file');
      return;
    }
    const url = (text || '').trim();
    if (!/^https?:\/\/\S+$/i.test(url)) { toast('Clipboard holds no URL'); return; }
    S.clipBusy = true; S.clipLog = ''; render();
    const e0 = E;
    const pollId = pollClipLog();
    let r;
    try {
      r = await api('/api/enrich/manual-link', jsonReq('POST', { url }));
    } finally {
      clearInterval(pollId);
    }
    S.clipBusy = false;
    if (E !== e0) return;
    if (r.status !== 200 || !r.body || !r.body.sha256) { render(); toast(errMsg(r, 'Capture failed')); return; }
    let short = url;
    try { const u = new URL(url); short = `${u.host}/…/${u.pathname.split('/').filter(Boolean).pop() || ''}`; } catch { /* keep */ }
    setAudio(r.body.sha256, `url · ${short}`, 'clipboard');
    S.sheet = null;
    render();
    toast('Captured from clipboard');
  }

  document.addEventListener('click', (e) => {
    if (!app.contains(e.target)) return;
    const b = e.target.closest('[data-act]');
    if (!b && S.dpop && S.vp === 'desktop' && !e.target.closest('.dupwrap')) {
      S.dpop = false;
      if (!e.target.closest('a[href]')) { S.menu = S.confirm = S.pick = null; render(); return; }
    }
    if (!b) {
      if (e.target.closest('a[href]')) { S.menu = S.confirm = S.pick = null; return; }
      if (S.sact || S.spop) { if (!e.target.closest('.menu')) { S.sact = S.spop = null; render(); } return; }
      if (S.menu || S.confirm || S.pick) { S.menu = S.confirm = S.pick = null; render(); }
      return;
    }
    if (b.disabled) return;
    const a = b.dataset.act; const v = b.dataset.v;
    // Clicking into a sense's own text edits it; it does not fold the row.
    if (a === 's-exp' && e.target.closest('[contenteditable]')) return;
    const sMenuWas = S.sact || S.spop;
    if (sMenuWas && !['s-use', 's-cmenu', 's-emenu'].includes(a)) { S.sact = null; S.spop = null; }
    // The desktop identical-notes popover closes on any click outside it.
    if (S.dpop && S.vp === 'desktop' && !b.closest('.dupwrap')) S.dpop = false;
    if ((S.menu || S.confirm) && !b.closest('.pop') && !['menu', 't-del', 'n-del', 'grdel'].includes(a)) { S.menu = S.confirm = null; }
    if (S.pick && a !== 'pickv' && a !== 'pick') S.pick = null;
    const st = E && S.sheet && E.cands[S.sheet.kind];
    switch (a) {
      case 'go': go(v); break;
      case 'tab': S.tab = v; render(); break;
      case 'pick': if (S.pick && S.pick.k === b.dataset.pick) S.pick = null; else openPick(b); render(); break;
      case 'pickv': {
        const D = pickDef(S.pick.k);
        if (D) D.set(v);
        if (!D || !D.multi) S.pick = null;
        render();
        if (E && D && S.pick === null && E.customPos) app.querySelector('#f_posc')?.focus();
        break;
      }
      case 'sheet': openSuggest(b.dataset.kind); break;
      case 'close': if (S.sheet && S.sheet.kind === 'dups') S.dpop = false; S.sheet = null; render(); break;
      case 'rerun': if (st) { S.sheet.spin = true; st.edited = st.q !== defaultQuery(S.sheet.kind); fetchKind(S.sheet.kind, { force: true }).then(() => { if (S.sheet) { S.sheet.spin = false; const ov = Object.keys(st.pq).filter((p) => st.pq[p] && st.pq[p].trim() && st.pq[p].trim() !== st.q).length; toast(`Ran ${enabledFor(S.sheet.kind).length} providers${ov ? ` · ${ov} with its own query` : ''}`); } }); render(); } break;
      case 'pqedit': {
        if (!st) break;
        const p = b.dataset.p;
        st.pqOpen[p] = !st.pqOpen[p];
        if (st.pqOpen[p] && st.pq[p] === undefined && settings().override_prefill !== false) st.pq[p] = st.q;
        // One box per provider in every kind now, so a provider's query
        // row exists exactly once and the bare selector is unambiguous.
        render();
        if (st.pqOpen[p]) app.querySelector(`[data-f="pq"][data-p="${CSS.escape(p)}"]`)?.focus();
        break;
      }
      // D6: Reset clears BOTH the per-provider query and its count.
      case 'pqreset': { if (!st) break; const p = b.dataset.p; delete st.pq[p]; if (st.pc) delete st.pc[p]; st.pqOpen[p] = false; fetchKind(S.sheet.kind, { only: p }); render(); toast(`${p} uses the shared query again`); break; }
      // D6: ad hoc, this note only, never written to settings and never
      // read by prefill. The provider is re-asked at the new count.
      case 'prerun': { if (!st) break; const p = b.dataset.p; S.sheet.pspin = p; fetchKind(S.sheet.kind, { only: p, force: true }).then(() => { if (S.sheet) { S.sheet.pspin = null; toast(`Ran ${p} with “${(st.P[p] && st.P[p].query) || st.q}”`); } }); render(); break; }
      case 'use': useCand(b.dataset.p, +b.dataset.i); break;
      case 'cplay': previewToggle(b.dataset.key, b.dataset.url); break;
      case 'play': playSelection(); break;
      case 'tradd': E.f.translations.push({ lang: (settings().default_target_langs || [])[0] || 'en', text: '' }); render(); { const A = app.querySelectorAll('[data-f="trt"]'); A[A.length - 1]?.focus(); } afterEdit(); break;
      case 'trdel': E.f.translations.splice(+b.dataset.i, 1); render(); break;
      case 'clip': clipCapture(); break;
      case 'upload': document.getElementById('fileIn').click(); break;
      case 'rsearch': runReuse(); break;
      case 'rattach': {
        const n = S.sheet && S.sheet.reuse && (S.sheet.reuse.rows || []).find((x) => x.id === v);
        if (!n) break;
        setAudio(n.audio_blob, `note · ${n.text}`, `note “${n.text}”`);
        S.sheet = null; render(); toast(`Attached the recording from “${n.text}”`);
        break;
      }
      case 'similar': {
        S.sheet = { kind: 'similar', anim: true, open: v || null, take: {}, dir: 'in' };
        const m = v && E.sim.find((x) => x.id === v);
        if (m) { S.sheet.dir = defaultDir(m); preTake(); }
        render();
        break;
      }
      case 'mergeopen': {
        if (S.sheet.open === v) S.sheet.open = null;
        else { S.sheet.open = v; const m = E.sim.find((x) => x.id === v); S.sheet.dir = defaultDir(m); preTake(); }
        render();
        break;
      }
      case 'mdir': S.sheet.dir = v; preTake(); render(); break;
      case 'take': S.sheet.take[v] = !S.sheet.take[v]; render(); break;
      // A refill asks first (design D2's confirmation); a plain merge runs.
      case 'merge': case 'mcommit': {
        const md = mergeModel(S.sheet);
        if (md && md.awayReady) { S.sheet.confirm = true; render(); } else runMerge();
        break;
      }
      case 'cfno': S.sheet.confirm = false; render(); break;
      case 'cfyes': runMerge(); break;
      case 'pickdraft': {
        const rf = S.sheet && S.sheet.rf;
        if (!rf) break;
        const o = (rf.rows || []).find((x) => x.id === v);
        rf.draft = rf.draft && rf.draft.id === v ? null : (o || null);
        render();
        break;
      }
      case 'dpop':
        S.dpop = !S.dpop;
        if (S.vp === 'phone') S.sheet = S.dpop ? { kind: 'dups', anim: true } : null;
        render();
        break;
      case 'dupmerge': {
        const m = E && E.dup.find((x) => x.id === v);
        if (!m || !E.id) break;
        S.dpop = false;
        // The mockup's default: the other note survives and this one goes —
        // unless this one is ready and the other a draft (keep the ready one).
        const openStatus = E.stored ? E.stored.status : 'draft';
        let keep = m.id; let away = E.id;
        if ((openStatus === 'ready' && m.status === 'draft') || mergeOutBlocked()) { keep = E.id; away = m.id; }
        S.sheet = { kind: 'merge', src: 'editor', anim: true, notes: { [m.id]: m }, other: m.id, ids: [E.id, m.id], keep, away, take: {}, rf: null, confirm: false, busy: false };
        retake(S.sheet);
        render();
        break;
      }
      case 'gmerge': {
        const g = D.groups && D.groups[+v];
        if (!g) break;
        const notes = {};
        g.notes.forEach((x) => { notes[x.id] = x; });
        const sh = { kind: 'merge', src: 'group', anim: true, key: g.key, type: g.type, notes, ids: g.notes.map((x) => x.id), keep: null, away: null, take: {}, rf: null, confirm: false, busy: false };
        sh.keep = sh.ids[0]; // ready first (the server orders them so)
        sh.away = pickAway(sh, sh.keep);
        S.sheet = sh;
        retake(sh);
        render();
        break;
      }
      case 'mkeep': {
        const sh = S.sheet;
        if (sh.src === 'editor') { sh.keep = v; sh.away = sh.ids.find((id) => id !== v); } else {
          sh.keep = v;
          if (!sh.away || sh.away === v) sh.away = pickAway(sh, v);
        }
        retake(sh);
        render();
        break;
      }
      case 'maway': S.sheet.away = v; retake(S.sheet); render(); break;
      case 'unlinkrule': E.f.grammar_rule_id = null; S.tab = 'meaning'; render(); afterEdit(); break;
      case 'simopen': go(`notes/${v}`); break;
      case 'menu': S.menu = S.menu ? null : (S.page === 'triage' ? 'triage' : 'note'); S.confirm = null; render(); break;
      case 't-del': case 'n-del': S.menu = null; S.confirm = 'delete'; render(); break;
      case 'grdel': S.confirm = 'rule'; render(); break;
      case 'cancel': S.confirm = null; render(); break;
      case 'del-yes': S.confirm = null; render(); if (S.page === 'triage') triageAction(tActions.del); else deleteNote(); break;
      case 'grdel-yes': S.confirm = null; deleteRule(); break;
      case 't-ready': triageAction(tActions.ready); break;
      case 't-skip': S.menu = null; triageAction(tActions.skip); break;
      case 't-prev': S.menu = null; if (!T.busy) { T.busy = true; goPrevious().finally(() => { T.busy = false; }); } break;
      case 't-back': S.menu = null; triageAction(tActions.back); break;
      case 't-save': S.menu = null; render(); triageAction(tActions.save); break;
      case 't-ready-here': S.menu = null; render(); triageAction(tActions.readyHere); break;
      case 'n-ready': S.menu = null; E.f.status = 'ready'; render(); saveNote(); break;
      case 'tdup': S.menu = null; render(); triageAction(tActions.dup); break;
      case 'prefill': prefill(); break;
      case 'prefill-force': S.menu = null; render(); prefill(true); break;
      case 'status': E.f.status = v; render(); break;
      case 'save': saveNote(); break;
      case 'dup': S.menu = null; render(); duplicateNote(); break;
      case 'new-save': createNote(v); break;
      case 'open': go(`notes/${v}`); break;
      case 'fsheet': S.sheet = { kind: 'filters', anim: true }; render(); break;
      case 'fset': fToggle(b.dataset.k, v); N.offset = 0; fetchNotes(); render(); break;
      case 'sortset': N.sort = v; N.offset = 0; fetchNotes(); render(); break;
      case 'frm': { const f = b.dataset.k; if (FDEF[f].single) N.F[f] = 'any'; else N.F[f] = N.F[f].filter((x) => x !== v); N.offset = 0; fetchNotes(); render(); break; }
      case 'freset': N.F = blankFilters(); N.sort = 'updated'; N.offset = 0; fetchNotes(); render(); break;
      case 'page': N.offset = Math.max(0, N.offset + Number(v) * N.limit); fetchNotes(); app.querySelector('.scroll').scrollTop = 0; break;
      case 'triage-these': {
        const filters = notesFilterParams();
        T.adhoc = { adhoc: true, name: 'These results', filters, sort: SORT_API[N.sort] };
        go('triage');
        S.pendingToast = 'Triaging the current filter';
        break;
      }
      case 'set': patchSettings({ [b.dataset.k]: v }); break;
      case 'qpre': patchSettings({ override_prefill: !(settings().override_prefill !== false) }); break;
      case 'poff': {
        const li = b.closest('li'); li.classList.toggle('off');
        saveProviderList(li.parentElement);
        break;
      }
      case 'gedit': G.edit = !G.edit; render(); break;
      // ---- the inflection gate (Item B)
      case 'g-pick': { const Gt = E && E.gate; if (!Gt) break; const i = +v; if (Gt.sel !== i) { Gt.sel = i; Gt.picked = true; stopGate(); } render(); break; }
      case 'g-stop': stopGate(); render(); break;
      case 'g-edit': {
        const Gt = E && E.gate; if (!Gt) break;
        const c = Gt.cands[Gt.sel] || { hw: E.f.headword, pos: E.f.pos, par: formParadigm(E.f.pos) };
        Gt.mode = 'edit'; Gt.edit = { hw: c.hw || '', pos: c.pos || '', par: { ...(c.par || {}) } };
        stopGate(); render(); app.querySelector('#g-hw')?.focus();
        break;
      }
      case 'g-back': if (E && E.gate) { E.gate.mode = 'pick'; E.gate.menu = false; } render(); break;
      case 'g-posmenu': if (E && E.gate) E.gate.menu = !E.gate.menu; render(); break;
      case 'g-setpos': {
        const ed = E && E.gate && E.gate.edit; if (!ed) break;
        ed.pos = v; E.gate.menu = false;
        ed.par = SHAPES[v] ? Object.fromEntries(shapeKeys(v).map((k) => [k, ed.par[k] || ''])) : {};
        render(); break;
      }
      case 'g-agree': agreeGate(); break;
      case 'g-reopen': prefill(); break;
      // ---- the senses editor (Item C)
      case 's-exp': E.sx.open[b.dataset.c] = !E.sx.open[b.dataset.c]; render(); break;
      case 's-cg': E.sx.cg[v] = b.getAttribute('aria-expanded') !== 'true'; render(); break;
      case 's-use': S.spop = null; S.sact = { id: b.dataset.s, at: S.vp === 'desktop' ? sAnchor(b) : null }; render(); break;
      case 's-new': if (sMenuWas && sMenuWas.id) sPerform({ kind: 'sug', a: sMenuWas.id }, `gap:${E.f.senses.length}`); render(); break;
      case 's-merge': if (sMenuWas && sMenuWas.id) sPerform({ kind: 'sug', a: sMenuWas.id }, `card:${v}`); render(); break;
      case 's-undo': sUndo(); render(); afterEdit(); break;
      case 's-close2': render(); break;
      case 's-cmenu': S.sact = null; S.spop = { kind: 'card', c: b.dataset.c, at: S.vp === 'desktop' ? sAnchor(b) : null }; render(); break;
      case 's-emenu': S.sact = null; S.spop = { kind: 'ex', c: b.dataset.c, i: +b.dataset.i, at: null }; render(); break;
      case 's-mv': {
        if (!sMenuWas) break;
        const i = sIdx(sMenuWas.c); const j = i + Number(v);
        if (j < 0 || j >= E.f.senses.length) break;
        sSnap(); const [x] = E.f.senses.splice(i, 1); E.f.senses.splice(j, 0, x);
        toastUndo(`Moved to ${circ(j + 1)}`); render(); afterEdit(); break;
      }
      case 's-split': if (sMenuWas) sPerform({ kind: 'line', a: sMenuWas.c, b: b.dataset.l }, `gap:${sIdx(sMenuWas.c) + 1}`); render(); break;
      case 's-cdel': { if (!sMenuWas) break; sSnap(); const n = sIdx(sMenuWas.c) + 1; delSense(sMenuWas.c); toastUndo(`Deleted ${circ(n)}`); render(); afterEdit(); break; }
      case 's-exto': {
        if (!sMenuWas) break;
        const z = v === 'tray' ? 'tray' : v === 'new' ? `gap:${E.f.senses.length}` : `card:${v}`;
        sPerform({ kind: 'ex', a: sMenuWas.c, b: sMenuWas.i }, z); render(); break;
      }
      case 's-exdel': sSnap(); takeEx(b.dataset.c, +b.dataset.i); toastUndo('Example removed'); render(); afterEdit(); break;
      case 's-exadd': { const c = sCard(b.dataset.c); if (!c) break; c.examples.push({ nb: '' }); render(); focusEd(`ex:${c._id}:${c.examples.length - 1}`); break; }
      case 's-ldel': { const c = sCard(b.dataset.c); if (!c) break; sSnap(); delete c.definition[b.dataset.l]; render(); afterEdit(); break; }
      case 's-addlang': { const c = sCard(b.dataset.c); if (!c) break; c.definition[b.dataset.l] = ''; render(); focusEd(`def:${c._id}:${b.dataset.l}`); break; }
      case 's-add': { const c = newSense({ def: { nb: '' } }); E.sx.open[c._id] = true; render(); focusEd(`def:${c._id}:nb`); break; }
      case 's-grp': patchSection('definitions', { grouping: v }, 'definitions'); break;
      // ---- Settings → Prefill / Definitions
      case 'pf-open': { const on = (settings().prefill || {}).on_open || {}; const cur = on[b.dataset.k] === true || (b.dataset.k === 'triage' && on.triage !== false); patchSection('prefill', { on_open: { [b.dataset.k]: !cur } }, 'prefill'); break; }
      case 'pf-delay': { const cur = ((settings().prefill || {}).auto_continue || {})[b.dataset.k] || 0; patchSection('prefill', { auto_continue: { [b.dataset.k]: Math.max(0, Math.min(30, cur + Number(v))) } }, 'prefill'); break; }
      case 'pf-gate': patchSection('prefill', { inflection_gate: (settings().prefill || {}).inflection_gate === false }, 'prefill'); break;
      case 'pf-stage': patchSection('prefill', { stages: { [b.dataset.k]: Number(v) } }, 'prefill'); break;
      case 'def-keep': {
        const p = b.dataset.p; const cur = keptLangs(p).slice();
        const i = cur.indexOf(v);
        if (i >= 0) { if (cur.length === 1) { toast('Keep at least one language'); break; } cur.splice(i, 1); } else cur.push(v);
        cur.sort((x, y) => SENSE_LANGS.indexOf(x) - SENSE_LANGS.indexOf(y));
        patchSection('definitions', { languages: { [p]: cur } }, 'definitions');
        break;
      }
      case 'def-step': {
        const k = b.dataset.k; const d = settings().definitions || {};
        const lo = k === 'prefill_senses' ? 1 : 0;
        patchSection('definitions', { [k]: Math.max(lo, Math.min(10, (d[k] ?? lo) + Number(v))) }, 'definitions');
        break;
      }
      case 'grsave': saveRule(); break;
      case 'qset': {
        const qe = S.sheet.qe; const k = b.dataset.k;
        if (b.dataset.single) qe.filters[k] = v;
        else {
          const cur = String(qe.filters[k] || '').split(',').map((x) => x.trim()).filter(Boolean);
          const i = cur.indexOf(v); if (i < 0) cur.push(v); else cur.splice(i, 1);
          qe.filters[k] = cur.join(',');
        }
        render();
        break;
      }
      case 'qsort': S.sheet.qe.sort = v; render(); break;
      case 'qsave': saveQueueFromSheet(); break;
      case 'qdel': {
        const qe = S.sheet.qe;
        if (S.sheet.confirmDel !== qe.id) { S.sheet.confirmDel = qe.id; toast('Press Delete queue again to delete it — the notes are not affected'); break; }
        api(`/api/settings/triage_queues/${qe.id}`, { method: 'DELETE' }).then(async (r) => {
          if (r.status !== 200) { toast(errMsg(r, 'Could not delete')); return; }
          T.queues = r.body; T.selectedId = (r.body[0] || {}).id || null;
          try { localStorage.setItem('stabbur_triage_queue_id', T.selectedId); } catch { /* ignore */ }
          S.sheet = null; await loadQueue(); toast('Queue deleted');
        });
        break;
      }
      default: break;
    }
  });

  document.addEventListener('input', (e) => {
    const el = e.target;
    // A senses line, example or complement (contenteditable, `data-ed`).
    const ed = el.closest && el.closest('[data-ed]');
    if (ed && E) {
      const [k, c, x] = ed.dataset.ed.split(':'); const t = ed.textContent;
      if (k === 'def') { const s = sCard(c); if (s) s.definition[x] = t; }
      else if (k === 'ex') { const list = c === 'tray' ? E.f.unsorted_examples : (sCard(c) || {}).examples; if (list && list[+x]) list[+x].nb = t; }
      else if (k === 'cpl') { const s = sCard(c); if (s) s.complement = t.trim(); }
      afterEdit();
      return;
    }
    // The gate's manual edit (Item B).
    if (el.dataset && el.dataset.g && E && E.gate && E.gate.edit) {
      if (el.dataset.g === 'hw') E.gate.edit.hw = el.value; else E.gate.edit.par[el.dataset.k] = el.value;
      return;
    }
    const f = el.dataset && el.dataset.f;
    if (!f) return;
    if (f === 'search') { N.q = el.value; N.offset = 0; fetchNotesSoon(); return; }
    if (f === 'rq') {
      const rf = S.sheet && S.sheet.rf;
      if (rf) { rf.q = el.value; clearTimeout(rfTimer); rfTimer = setTimeout(() => fetchRefill(rf, false), 250); }
      return;
    }
    if (f === 'q') { const st = E && S.sheet && E.cands[S.sheet.kind]; if (st) { st.q = el.value; st.edited = true; } return; }
    if (f === 'pq') { const st = E && S.sheet && E.cands[S.sheet.kind]; if (st) st.pq[el.dataset.p] = el.value; return; }
    if (f === 'reuseq') { if (S.sheet) (S.sheet.reuse || (S.sheet.reuse = {})).q = el.value; return; }
    if (f === 'valc') {
      applyLook({ ...settings(), value_color: 'custom', value_color_custom: el.value });
      el.parentElement.style.setProperty('--c', el.value);
      app.querySelectorAll('.sw').forEach((x) => x.setAttribute('aria-pressed', x.classList.contains('swc')));
      return;
    }
    if (f === 'ghtml') { G.html = el.value; return; }
    if (f === 'gtitle') { G.title = el.value.replace(/\n/g, ' '); el.style.height = 'auto'; el.style.height = `${el.scrollHeight}px`; return; }
    if (f === 'qname') { if (S.sheet && S.sheet.qe) S.sheet.qe.name = el.value; return; }
    if (f === 'qq') { if (S.sheet && S.sheet.qe) S.sheet.qe.filters.q = el.value; return; }
    if (f === 'langs') return;
    if (!E) return;
    const F = E.f;
    if (f === 'text') {
      F.text = el.value.replace(/\n/g, ' ');
      if (el.value !== F.text) el.value = F.text;
      if (!E.headwordDirty) { F.headword = deriveLemmaGuess(F.text); const l = app.querySelector('#f_headword'); if (l) l.value = F.headword; }
      if (!CSS.supports('field-sizing', 'content')) { el.style.height = 'auto'; el.style.height = `${el.scrollHeight}px`; }
    } else if (f === 'headword') { F.headword = el.value; E.headwordDirty = true; delete E.prov.headword; }
    else if (f === 'ipa') { F.transcription = el.value; delete E.prov.ipa; }
    else if (f === 'posc') {
      F.pos = el.value.trim(); delete E.prov.pos;
      const np = app.querySelector('.nopara');
      if (np && !SHAPES[F.pos]) np.textContent = F.pos ? `No paradigm for ${F.pos}` : 'Choose a part of speech to see its paradigm';
    }
    else if (f === 'infl') { F.inflections[el.dataset.k] = el.value; delete E.prov.inflections; }
    else if (f === 'trt') { F.translations[+el.dataset.i].text = el.value; delete E.prov.translations; }
    afterEdit();
  });

  document.addEventListener('change', async (e) => {
    const el = e.target;
    if (el.id === 'fileIn') {
      const file = el.files[0];
      el.value = '';
      await uploadAudioFile(file);
      return;
    }
    const f = el.dataset && el.dataset.f;
    // A paradigm part of speech typed into the custom field: show its slots
    // (and leave custom mode for one of the six). Deferred past a click in
    // progress, so the Save it was blurred for still lands (C24).
    if (f === 'posc' && E && SHAPES[E.f.pos]) {
      if (POS.includes(E.f.pos)) E.customPos = false;
      const typed = shapeKeys(E.f.pos).some((k) => hasText(E.f.inflections[k]));
      if (!typed && E.stored && E.stored.pos === E.f.pos) E.f.inflections = { ...E.f.inflections, ...normInfl(E.stored.inflections) };
      renderAfterClick();
    }
    if (f === 'valc') patchSettings({ value_color: 'custom', value_color_custom: el.value });
    if (f === 'langs') {
      const langs = el.value.split(',').map((s) => s.trim().toLowerCase()).filter(Boolean);
      patchSettings({ default_target_langs: langs });
    }
    if (f === 'ytclipBefore') {
      const n = Math.min(30, Math.max(1, parseInt(el.value, 10) || 5));
      el.value = n;
      patchSettings({ youtube_clip_before_sec: n });
    }
    if (f === 'ytclipAfter') {
      const n = Math.min(30, Math.max(1, parseInt(el.value, 10) || 5));
      el.value = n;
      patchSettings({ youtube_clip_after_sec: n });
    }
  });

  document.addEventListener('keydown', (e) => {
    const t = e.target;
    if (e.key === 'Enter' && t.classList && (t.classList.contains('hw') || t.classList.contains('ttl'))) { e.preventDefault(); return; }
    // A senses line is one line: Enter finishes it.
    if (e.key === 'Enter' && t.dataset && t.dataset.ed) { e.preventDefault(); t.blur(); return; }
    if (e.key === 'Enter' && t.dataset) {
      if (t.dataset.f === 'q') { e.preventDefault(); app.querySelector('[data-act="rerun"]')?.click(); return; }
      if (t.dataset.f === 'pq') { e.preventDefault(); app.querySelector(`[data-act="prerun"][data-p="${CSS.escape(t.dataset.p)}"]`)?.click(); return; }
      if (t.dataset.f === 'reuseq') { e.preventDefault(); runReuse(); return; }
    }
    if (e.key === 'Enter' && t.tagName === 'TR' && t.dataset.act === 'open') { go(`notes/${t.dataset.v}`); return; }
    // SM13: Enter is Continue while the gate is open.
    if (e.key === 'Enter' && gateOpen() && !S.sheet && !/^(TEXTAREA|BUTTON|A)$/.test(t.tagName)) { e.preventDefault(); agreeGate(); return; }
    if (e.key === 'Escape' && (S.sact || S.spop)) { S.sact = S.spop = null; render(); return; }
    if (e.key === 'Escape' && S.sheet && S.sheet.confirm) { S.sheet.confirm = false; render(); return; }
    if (e.key === 'Escape' && (S.sheet || S.menu || S.confirm || S.pick || S.dpop)) { S.sheet = S.menu = S.confirm = S.pick = null; S.dpop = false; render(); return; }
    // Triage keys (desktop hints, but they work wherever a keyboard is):
    // never while typing, never under a sheet or a confirmation.
    if (S.page !== 'triage' || !E || S.sheet || S.confirm || e.metaKey || e.ctrlKey || e.altKey) return;
    if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement && document.activeElement.tagName)) return;
    const map = { d: 't-del', s: 't-skip', t: 't-prev', r: 't-ready', e: 't-back', m: 't-save', l: 'prefill' };
    const act = map[e.key.toLowerCase()];
    if (!act) return;
    e.preventDefault();
    const fake = document.createElement('button');
    fake.dataset.act = act; fake.hidden = true;
    app.appendChild(fake); fake.click(); fake.remove();
  });

  // A re-render while a pointer is down would replace the element under it
  // and swallow the click, so it waits until that click has been handled.
  let pointerDown = false;
  let renderPending = false;
  function renderAfterClick() {
    if (!pointerDown) { render(); return; }
    renderPending = true;
  }
  document.addEventListener('pointerdown', () => { pointerDown = true; }, true);
  document.addEventListener('pointerup', () => {
    pointerDown = false;
    if (renderPending) { renderPending = false; setTimeout(render, 0); }
  }, true);

  // A scroll that MOVES the page closes an open picker, as in the reference.
  //
  // Not every scroll event is such a move. `render()` replaces #app's
  // innerHTML, which resets .scroll's scrollTop to 0, and then restores it —
  // and that restore dispatches a scroll event which lands here in the
  // capture phase. Closing on it meant that OPENING a picker closed it
  // again, since opening one renders; and only on a scrolled page, which is
  // exactly the operator's "sometimes I can't open them at all" (design D1).
  // So the position is compared against the one recorded when the picker
  // opened: restoring to it is not a scroll by the operator.
  app.addEventListener('scroll', (e) => {
    if (!S.pick) return;
    // Scrolling the menu's own list is using it, not scrolling away from
    // it: a picker with more entries than fit (the grammar rules, the
    // languages) overflows and must survive a wheel inside itself.
    if (e.target && e.target.closest && e.target.closest('.menu')) return;
    const sc = scroller();
    if (e.target === sc && sc.scrollTop === S.pick.sc) return;
    S.pick = null;
    app.querySelector('.menu')?.remove();
  }, true);
  mq.addEventListener('change', () => {
    S.vp = mq.matches ? 'desktop' : 'phone'; S.pick = null;
    if (S.dpop) { S.dpop = false; if (S.sheet && S.sheet.kind === 'dups') S.sheet = null; }
    render();
  });
  window.addEventListener('hashchange', router);
  window.addEventListener('beforeunload', (e) => { if (E && E.ctx !== 'triage' && isDirty()) { e.preventDefault(); e.returnValue = ''; } });

  /* -------------------------------------------------------------- boot -- */
  loadSettings().then(router);
})();
