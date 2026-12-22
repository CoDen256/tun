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
  // `render()` rebuilds `mainEl` only. `xLayer` (Item F's Related drawer and
  // create popup) is a sibling it never touches, so the popup's DOM, scroll
  // and focus survive any render (SM37). `display: contents` keeps the
  // page's own children laid out as children of #app.
  const mainEl = document.createElement('div');
  mainEl.id = 'main';
  mainEl.style.display = 'contents';
  const xLayer = document.createElement('div');
  xLayer.id = 'xlayer';
  // notes-additional-features NA1: the picker popover (`S.pick`) lives in its
  // own layer, so a render that refreshes the list behind it (the Created /
  // Updated range re-filtering) never rebuilds the date input being typed
  // into — a rebuilt <input type="date"> loses its focused segment.
  const menuEl = document.createElement('div');
  menuEl.id = 'menulayer';
  menuEl.style.display = 'contents';
  app.append(mainEl, menuEl, xLayer);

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
    swap: '<path d="M8 20V5l-3 3M16 4v15l3-3"/>',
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
    into: '<path d="M5 5.5h6a5 5 0 015 5v8"/><path d="M12 15l4 4 4-4"/>',
    // senses-editor-rehaul SR4: the senses undo/redo pair.
    undo: '<path d="M9 14L4.5 9.5 9 5"/><path d="M4.5 9.5H14a5.5 5.5 0 010 11h-3"/>',
    redo: '<path d="M15 14l4.5-4.5L15 5"/><path d="M19.5 9.5H10a5.5 5.5 0 000 11h3"/>',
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
    word: ['headword', 'pos', 'inflections', 'variants', 'transcription', 'audio', 'senses', 'unsorted_examples'],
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
  const KINDS = { pos: 'Part of speech', ipa: 'Pronunciation', translations: 'Translations', inflections: 'Inflections', audio: 'Audio', stt: 'Text from audio', definitions: 'Senses', expressions: 'Expressions' };
  // Which smia endpoint (and which Settings provider list) a sheet reads.
  // Part of speech has no endpoint of its own: it reads the inflections
  // lookup's reported `pos` (smia-enrichment-panel design D5).
  const API_KIND = { pos: 'inflections', inflections: 'inflections', ipa: 'ipa', translations: 'translations', audio: 'tts', definitions: 'definitions', expressions: 'expressions' };
  // Providers that are LINKS at the bottom of the audio sheet, never boxes
  // (design D9): they have no API, so they can only ever hand back a URL.
  // They come from smia's own `/links` kind (one call, no provider), ordered
  // and switched by the `links` provider list — never from /tts (SM30).
  //
  // CORRECTED 2026-12-15: this read `['forvo', 'filmot']`. forvo HAS an API
  // now (smia's `link-providers`) and is a real `/tts` provider again, so
  // listing it here hid it from the audio sheet's provider boxes and from
  // Settings → Audio → Providers — one of the two places that made it look
  // like a cache that would not refresh. It is still a link as well; the
  // `links` list below is what draws that, and the two are independent.
  const LINKP = ['filmot', 'filmot_channels'];
  // Settings lists, in the reference's order. `pos` is its own list (served
  // from the inflections lookup, ordered independently); `stt` is smia's.
  // The Settings lists, in the reference's order, with the translations
  // entry expanded to one list per target language (design D4) — the
  // generic translations list is not shown, it is only the seed a new
  // language's list resolves from.
  // stabbur-senses-model SM30/SM36: IPA, audio (+ links) and expressions
  // have their own Settings sections now, beside their dialect lists and
  // grouping; this generic list keeps the rest.
  const settingsKinds = () => [
    ['pos', 'Part of speech'],
    ...targetLangs().map((lang) => [trKey(lang), `Translations · ${lang}`]),
    ['inflections', 'Inflections'],
    ['stt', 'Text from audio'],
  ];
  // Which Settings provider list a sheet follows (the endpoint is API_KIND).
  const PREF_KIND = { pos: 'pos', inflections: 'inflections', ipa: 'ipa', translations: 'translations', audio: 'tts', stt: 'stt', definitions: 'definitions', expressions: 'expressions' };
  // SM26/SM27/SM30: smia's six dialects; the audio list adds `unassigned`
  // (speakers with no dialect, dict.cc's). The defaults are the server's
  // (settings_store.py) and are read from GET /api/settings.
  const UNASSIGNED = 'unassigned';
  const LANG_FALLBACK = ['en', 'de', 'fr', 'sv', 'es'];
  // stabbur-duplicates: Duplicates sits between Notes and Grammar.
  const NAV = [['triage', 'Triage'], ['notes', 'Notes'], ['dups', 'Duplicates'], ['grammar', 'Grammar'], ['settings', 'Settings']];

  // smia's `_pos_for()` fallback tokens, mapped onto the canonical six.
  const POS_FALLBACK_MAP = { prep: 'preposisjon', konj: 'konjunksjon', sbu: 'konjunksjon', subst: 'substantiv' };
  function canonicalPos(raw) {
    if (!raw) return null;
    return POS.includes(raw) ? raw : (POS_FALLBACK_MAP[raw] || null);
  }

  // stabbur-senses-model task 4.6: part of speech still ORDERS candidates
  // and never filters them (stabbur-triage-queues D5), but the ordering is
  // smia's now — stabbur sends the note's `pos` as a hint and draws what
  // comes back in smia's order. The client-side tag parsing and re-ordering
  // (`contextPosTag`, `normalizePosTag`, `orderByPos`) are gone with it.

  // stabbur-senses-model SM17: paradigm slot values are stored AS SMIA SENDS
  // THEM (`å kaste`, `har kastet`, `en tank`) — nothing is stripped. The
  // noun's article slot comes from smia's `paradigm.article`. The headword
  // comes only from the gate or smia (never derived from the text).
  const LEMMA_PREFIX_STOPWORDS = new Set(['en', 'ei', 'et', 'å']);
  // Audio on a note type with no headword searches the text as written,
  // only a leading article or infinitive marker stripped.
  function audioTextQuery(text) {
    const tokens = (text || '').trim().split(/\s+/).filter(Boolean);
    if (tokens.length <= 1) return tokens[0] || '';
    let start = 0;
    while (start < tokens.length - 1 && LEMMA_PREFIX_STOPWORDS.has(tokens[start].toLowerCase())) start += 1;
    return tokens.slice(start).join(' ');
  }

  // stabbur stores the macro-language "no"; smia's providers want "nb".
  const smiaLang = (sourceLang) => (sourceLang === 'no' ? 'nb' : (sourceLang || 'nb'));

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
    F: blankFilters(), sort: 'updated_desc', sortExplicit: false, limit: null, offset: 0,
    rows: [], total: 0, all: null, loading: false, seq: 0, error: null,
  };
  const G = { list: null, rule: null, used: [], edit: false, title: '', html: '', isNew: false, loading: false };
  // stabbur-duplicates: the Duplicates page.
  const D = { groups: null, groupCount: 0, readyCount: 0, error: null, seq: 0 };

  // note-list-filters NL1: one flat filter object, the SAME shape a stored
  // queue uses (settings_store.py QUEUE_FILTER_KEYS) — multi-value fields
  // are comma-joined strings, a key is simply absent when it means "any".
  // This is what lets the Notes list and the queue editor share every
  // rendering and event-handling helper below (`ctx` is 'n' or 'q').
  function blankFilters() { return {}; }
  const ORIGIN_OPTS = [['manual', 'Manual'], ['capture', 'Capture'], ['import', 'Import']];
  const LANG_OPTS = [['no', 'no'], ['de', 'de'], ['en', 'en']];
  const PRES_FIELDS = [
    ['audio_blob', 'Audio'], ['transcription', 'IPA'], ['inflections', 'Inflections'],
    ['senses', 'Senses'], ['unsorted_examples', 'Unsorted examples'], ['translations', 'Translations'],
    ['headword', 'Headword'],
  ];
  const SEARCH_SCOPES = [['text', 'Text'], ['senses', 'Senses'], ['examples', 'Examples'], ['translations', 'Translations']];
  const DATE_QUICK = [['today', 'Today'], ['7d', '7 days'], ['30d', '30 days']];
  const QUICK_DAYS = { today: 0, '7d': 7, '30d': 30 };
  // NL4: the nine sortable columns, in header order; Created/Updated/Audio
  // start descending (the first click), everything else ascending.
  const SORT_COLS = [
    ['text', 'Text'], ['type', 'Type'], ['pos', 'Part of speech'], ['translation', 'Translation'],
    ['origin', 'Origin'], ['status', 'Status'], ['audio', 'Audio'], ['created', 'Created'], ['updated', 'Updated'],
  ];
  const SORT_DESC_FIRST = new Set(['created', 'updated', 'audio']);
  function ctxF(ctx) { return ctx === 'q' ? S.sheet.qe.filters : N.F; }
  function multiVals(F, k) { return String(F[k] || '').split(',').map((x) => x.trim()).filter(Boolean); }
  function setMulti(F, k, vals) { if (vals.length) F[k] = vals.join(','); else delete F[k]; }
  function toggleMulti(F, k, v) { const cur = multiVals(F, k); const i = cur.indexOf(v); if (i < 0) cur.push(v); else cur.splice(i, 1); setMulti(F, k, cur); }
  function setSingle(F, k, v) { if (!v || v === 'any') delete F[k]; else F[k] = v; }
  // NL5: scope is "every scope" when the key is absent — toggling off the
  // last active one is a no-op (at least one scope always stays on).
  function activeScopes(F) { return F.scope ? multiVals(F, 'scope') : SEARCH_SCOPES.map(([k]) => k); }
  function toggleScope(F, k) {
    const cur = activeScopes(F);
    const next = cur.includes(k) ? cur.filter((x) => x !== k) : [...cur, k];
    if (!next.length) return;
    setMulti(F, 'scope', next.length === SEARCH_SCOPES.length ? [] : next);
  }
  function daysAgoISO(n) { const d = new Date(); d.setDate(d.getDate() - n); return d.toISOString().slice(0, 10); }
  // NL2: a quick chip (today/7d/30d) is stored RELATIVE (`${k}_quick`) so a
  // saved queue's "last 7 days" always means the seven days before the
  // moment it is read, never a frozen window — resolved to an absolute
  // `from` only here, right before the request goes out.
  function resolveDateRange(F, k) {
    const quick = F[`${k}_quick`];
    if (quick) return { from: daysAgoISO(QUICK_DAYS[quick]), to: '' };
    return { from: F[`${k}_from`] || '', to: F[`${k}_to`] || '' };
  }
  function setDateQuick(F, k, v) {
    const cur = F[`${k}_quick`];
    delete F[`${k}_from`]; delete F[`${k}_to`];
    if (cur === v) delete F[`${k}_quick`]; else F[`${k}_quick`] = v;
  }
  function setDateBound(F, k, which, v) {
    delete F[`${k}_quick`];
    if (v) F[`${k}_${which}`] = v; else delete F[`${k}_${which}`];
  }
  const DSHORT_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function dshort(d) { if (!d) return ''; const [, m, dd] = d.split('-'); return `${+dd} ${DSHORT_MONTHS[+m - 1]}`; }
  function dateRangeLabel(F, k) {
    const quick = F[`${k}_quick`];
    if (quick) return quick === 'today' ? 'today' : `last ${QUICK_DAYS[quick]} days`;
    const from = F[`${k}_from`]; const to = F[`${k}_to`];
    if (from && to) return `${dshort(from)} – ${dshort(to)}`;
    if (from) return `from ${dshort(from)}`;
    if (to) return `until ${dshort(to)}`;
    return '';
  }
  function notesRowsPerPage() { return N.limit || settings().notes_rows_per_page || 50; }

  /* -------------------------------------------------- settings + look -- */
  const DEFAULT_SETTINGS = {
    default_target_langs: ['en', 'de'], providers: {}, triage_navigate_save: 'autosave',
    override_prefill: true, theme: 'auto', value_color: 'blue', value_color_custom: null,
    youtube_clip_before_sec: 5, youtube_clip_after_sec: 5,
    // note-list-filters NL7: the Rows-per-page picker (D165, operator-level).
    notes_rows_per_page: 50,
    // stabbur-senses-model: the Settings sections (settings_store.py
    // SECTION_DEFAULTS), used only until the first settings read lands.
    prefill: { on_open: { triage: true, editor: false }, inflection_gate: true, auto_continue: { triage: 0, editor: 0 }, next_tab_after_continue: { triage: true, editor: true }, stages: { definitions: 2, ipa: 2, audio: 2, expressions: 2 } },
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
  async function refreshProviders() {
    setSaveStatus('providers', 'Asking smia…', '');
    const r = await api('/api/settings/providers/refresh', { method: 'POST' });
    if (r.status !== 200) {
      setSaveStatus('providers', errMsg(r, 'Could not reach smia'), 'bad');
      return;
    }
    const before = JSON.stringify((settings().providers) || {});
    if (r.body && r.body.settings) { S.settings = r.body.settings; applyLook(S.settings); }
    else await loadSettings();
    const changed = JSON.stringify((settings().providers) || {}) !== before;
    const dropped = Object.entries((r.body && r.body.excluded) || {})
      .map(([kind, names]) => `${kind}: ${names.join(', ')}`);
    // Three different outcomes, said apart — "nothing happened" and "smia
    // offers it but stabbur will not list it" are not the same answer.
    let note = changed ? 'Updated from smia' : 'Already up to date';
    if (dropped.length) note += ` · not listed here: ${dropped.join('; ')}`;
    setSaveStatus('providers', note, changed ? 'ok' : '');
    render();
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
    Object.entries(infl || {}).forEach(([k, v]) => { out[k] = v == null ? '' : String(v); });
    return out;
  }
  // stabbur-senses-model: a sense is {definition: {lang: text}, complement?,
  // examples: [{nb, en?, de?}], provider?} (SM1); the form holds a deep copy.
  // `_id` is the editor's own handle on a sense (open rows, "Used ③",
  // drag targets); cleanSense never sends it.
  let senseSeq = 0;
  const nextSid = () => `s${++senseSeq}`;
  // senses-editor-rehaul SR1: a definition language is a LIST of pills, never
  // a joined string. Pill equality mirrors routes/notes.py's `pill_key`
  // exactly (tests/test_shared_copies.py cuts THIS copy out and compares it
  // against the Python one) — do not rename/move this function or its
  // marker comments.
  const PILL_ARTICLES = ['a', 'an', 'the', 'to', 'der', 'die', 'das', 'ein', 'eine'];
  function pillKey(text) {
    const key = String(text || '').trim().replace(/\s+/g, ' ').toLowerCase();
    for (const article of PILL_ARTICLES) {
      const prefix = `${article} `;
      if (key.startsWith(prefix) && key.length > prefix.length) return key.slice(prefix.length);
    }
    return key;
  }
  const copyDef = (def) => Object.fromEntries(Object.entries(def || {}).map(([l, v]) => [l, Array.isArray(v) ? [...v] : v]));
  const copySense = (x) => ({
    ...x,
    _id: (x && x._id) || nextSid(),
    definition: copyDef(x && x.definition),
    examples: ((x && x.examples) || []).map((ex) => ({ ...ex })),
  });
  function formFrom(n) {
    return {
      text: n.text || '', type: n.type || 'word', pos: n.pos || '', headword: n.headword || '',
      inflections: normInfl(n.inflections), audio_blob: n.audio_blob || null, audio_sel_ms: n.audio_sel_ms || null,
      // NA5 / D175: alternative spellings, each its own headword + paradigm.
      variants: (n.variants || []).map((v) => ({ headword: (v && v.headword) || '', inflections: normInfl(v && v.inflections) })),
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
  // SR1: each language's pills are trimmed, empties dropped, and a pill
  // equal (pillKey) to one already kept is dropped too — the client mirror
  // of routes/notes.py's `_clean_definition_pills`.
  function cleanDefinition(def) {
    const out = {};
    Object.entries(def || {}).forEach(([l, v]) => {
      const arr = Array.isArray(v) ? v : [];
      const seen = new Set(); const pills = [];
      arr.forEach((p) => {
        const t = String(p ?? '').trim();
        if (!t) return;
        const k = pillKey(t);
        if (seen.has(k)) return;
        seen.add(k); pills.push(t);
      });
      if (pills.length) out[l] = pills;
    });
    return out;
  }
  function cleanSense(x) {
    const out = { definition: cleanDefinition(x.definition), examples: (x.examples || []).map(cleanExample).filter(Boolean) };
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
  // `e` is the editor `f` belongs to: a save that waited its turn may run
  // after another note was opened.
  function payload(f, withStatus, e = E) {
    let inflections;
    const unseen = e && e.shapeSeen !== f.pos;
    if (SHAPES[f.pos] && !unseen) {
      inflections = {};
      shapeKeys(f.pos).forEach((k) => {
        const v = (f.inflections[k] || '').trim();
        if (v) inflections[k] = v;
      });
    } else {
      inflections = (e && e.stored && e.stored.inflections) || {};
    }
    const p = {
      text: f.text.trim(), type: f.type, pos: f.pos.trim() || null, headword: f.headword.trim() || null, inflections,
      audio_blob: f.audio_blob || null, audio_sel_ms: f.audio_blob ? (f.audio_sel_ms || null) : null,
      transcription: f.transcription.trim() || null,
      // NA5: a block left blank is not a value; empty slots are dropped.
      variants: (f.variants || []).map((v) => ({
        headword: v.headword.trim(),
        inflections: Object.fromEntries(Object.entries(v.inflections || {}).map(([k, x]) => [k, String(x ?? '').trim()]).filter(([, x]) => x)),
      })).filter((v) => v.headword || Object.keys(v.inflections).length),
      translations: f.translations.filter((t) => t.text.trim()).map((t) => ({ lang: (t.lang || '').trim(), text: t.text.trim() })),
      // Every field travels whatever the type (SM7: hidden, never deleted).
      senses: f.senses.map(cleanSense).filter((x) => !senseIsBlank(x)),
      unsorted_examples: f.unsorted_examples.map(cleanExample).filter(Boolean),
      grammar_rule_id: f.grammar_rule_id ?? null, source_lang: f.source_lang || 'no',
    };
    if (withStatus) p.status = f.status;
    return p;
  }
  // Two payloads compare by value: the order of the inflection keys is the
  // database's, not the operator's.
  const canon = (p) => JSON.stringify({ ...p, inflections: Object.fromEntries(Object.entries(p.inflections || {}).sort(([a], [b]) => (a < b ? -1 : 1))) });
  // The saved state the form is compared against: what the note holds
  // (`baseP`), and whether it still holds an empty sense (`mark`).
  function setBase(e) {
    e.baseP = payload(e.f, e.ctx === 'note', e);
    e.mark = storedEmpty(e);
  }

  function newEditor(ctx, note) {
    E = {
      ctx, id: note && note.id ? note.id : null, stored: note && note.id ? note : null,
      f: formFrom(note || {}), baseP: null, mark: false, sim: [], simLoaded: false, dup: [], dupSig: null, dupSeq: 0,
      cands: {}, audioFrom: note && note.audio_blob ? 'stored' : '',
      customPos: false, prefilling: false, seq: (E ? E.seq : 0) + 1,
      // stabbur-senses-model: the inflection gate (Item B) and the senses
      // editor's own state (Item C: open rows, taken suggestions, flash).
      gate: null, s1q: {}, pend: {}, au: {},
      // autosave: has the operator changed anything yet; its timer; and
      // whether the note was deleted, merged away or refilled under it.
      armed: false, at: 0, afrom: 0, queued: false, hold: false, dead: false, sig: null,
      // senses-editor-rehaul SR4: a capped undo/redo STACK (not a single
      // snapshot) covers every senses edit of the open note; `edit` is the
      // one pill currently being edited inline (desktop).
      sx: { open: {}, used: {}, cg: {}, flash: null, undo: [], redo: [], edit: null, bind: {}, hold: null },
    };
    clearInterval(gateTick);
    xClose();
    E.customPos = !!(E.f.pos && !POS.includes(E.f.pos));
    E.shapeSeen = E.f.pos; // the form's inflections are the stored ones
    setBase(E);
    if (E.f.audio_blob) loadWave(E.f.audio_blob);
    S.tab = 'word'; S.dpop = false;
    checkIdentical(true);
    return E;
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
    setBase(E);
    E.dead = false;
    E.dupSig = null; // re-ask: a save or merge can change who is identical
    if (E.f.audio_blob) loadWave(E.f.audio_blob);
  }
  const isDirty = (e = E) => !!e && (e.mark || canon(payload(e.f, e.ctx === 'note', e)) !== canon(e.baseP));
  // stabbur-refurbishing-fixes D8: a stored note still holding an empty
  // sense (from before the rule) opens dirty — the editor's sweep has
  // already removed it, and Save is what persists that removal.
  const storedEmpty = (e) => !!e.id && (e.f.senses || []).some((c) => senseEmpty(c));

  /* -------------------------------------------------------- autosave -- */
  // note-autosave-and-sense-layout. Every write to one note goes through
  // that note's chain (D1), so an older payload never lands after a newer
  // one. A save works on the editor object it was given, never on `E`: by
  // the time it runs or answers, another note may be open.
  const AUTO_QUIET = 1000; // after the last change
  const AUTO_MAX = 5000; // …and at least this often while typing
  const LEAVE_WAIT = 3000; // the longest a page waits for a save before it reads
  const autosaveOn = () => (settings().triage_navigate_save || 'autosave') !== 'manual';
  const CHAINS = new Map(); // note id -> { tail, busy, auto, op, failed }
  const WAITING = new Set(); // editors whose autosave is queued, not started
  function chain(id) {
    if (!CHAINS.has(id)) CHAINS.set(id, { tail: Promise.resolve(), busy: 0, auto: 0, op: 0, failed: null });
    return CHAINS.get(id);
  }
  function inChain(ids, job) {
    const cs = ids.map(chain);
    const run = Promise.all(cs.map((c) => c.tail)).then(job);
    const tail = run.catch(() => {}).then(() => { cs.forEach((c) => { c.busy -= 1; }); });
    cs.forEach((c) => { c.busy += 1; c.tail = tail; });
    return run;
  }
  // `keepalive` lets a save outlive the page. The browser allows 64 KB of
  // such bodies at a time; a larger one goes as a normal request.
  let keepBytes = 0;
  async function sendPatch(id, body) {
    const req = jsonReq('PATCH', body); const n = new Blob([req.body]).size;
    const keep = keepBytes + n <= 60000;
    if (keep) { keepBytes += n; req.keepalive = true; }
    try { return await api(`/api/notes/${id}`, req); } finally { if (keep) keepBytes -= n; }
  }
  // Only ever called from inside the note's chain.
  async function patchNote(e, body) {
    const r = await sendPatch(e.id, body);
    if (r.status === 200) landed(e, body, r.body);
    return r;
  }
  // D2: a save moves the baseline to the form AS SENT and leaves the form
  // alone — whatever was typed meanwhile is simply still unsaved.
  function landed(e, body, row) {
    e.stored = row; e.mark = false;
    const sent = {};
    Object.keys(e.baseP).forEach((k) => { if (k in body) sent[k] = body[k]; });
    e.baseP = { ...e.baseP, ...sent };
    chain(e.id).failed = null; // a failed older save must not be retried over this
    paintFailed();
    const qi = T.queue.findIndex((n) => n.id === row.id);
    if (qi !== -1) T.queue[qi] = row;
    // The same note reopened before this save landed, and not touched yet:
    // it shows the older content.
    if (E && E !== e && E.id === e.id && !E.armed && !isDirty()) { rebase(row); render(); }
    refreshSave();
  }
  // A save the operator asked for. `mk` builds the body when its turn comes;
  // null means there turned out to be nothing to send.
  function saveNow(e, mk) {
    clearTimeout(e.at);
    return inChain([e.id], () => {
      if (e.dead) return { status: 0, body: { error: 'This note has changed — open it again' } };
      const body = mk();
      return body ? patchNote(e, body) : null;
    });
  }
  // After such a save the form takes the server's cleaned-up version, unless
  // more was typed while it ran.
  function adopt(e, row) {
    if (E !== e) return;
    if (!isDirty()) rebase(row);
    render();
  }
  // D3: never the status, and never a blank text.
  function autoBody(e) {
    const p = payload(e.f, false, e);
    if (!p.text) delete p.text;
    return p;
  }
  const outstanding = (e) => e.mark || canon({ ...e.baseP, ...autoBody(e) }) !== canon(e.baseP);
  const noteName = (e) => e.f.text.trim() || (e.stored && e.stored.text) || 'This note';
  async function sendAuto(e, body) {
    const c = chain(e.id);
    c.auto += 1; refreshSave();
    let r;
    try { r = await patchNote(e, body); } finally { c.auto -= 1; }
    if (r.status !== 200) { c.failed = { e, body, name: noteName(e) }; paintFailed(); }
    refreshSave();
    return r;
  }
  function autoSave(e) {
    clearTimeout(e.at); e.at = 0; e.afrom = 0;
    if (!e.id || !e.armed || e.dead || e.queued || !autosaveOn()) return;
    const c = chain(e.id);
    // Failed: the server may or may not have it, so send again even if the
    // form is back to the old content.
    const needed = () => outstanding(e) || !!(c.failed && c.failed.e === e);
    if (!needed() && !c.busy) return;
    e.queued = true; WAITING.add(e);
    inChain([e.id], () => {
      e.queued = false; WAITING.delete(e);
      return !e.hold && !e.dead && needed() ? sendAuto(e, autoBody(e)) : null;
    }).catch((err) => console.error(err));
  }
  // Called after every edit and every render: a changed form (re)starts the
  // clock, whatever changed it.
  function autoWatch() {
    const e = E;
    if (!e || !e.id || !e.armed || e.dead || !autosaveOn()) return;
    const sig = canon(autoBody(e));
    if (sig === e.sig) return;
    e.sig = sig;
    const now = Date.now();
    if (!e.afrom) e.afrom = now;
    clearTimeout(e.at);
    e.at = setTimeout(() => autoSave(e), Math.max(0, Math.min(AUTO_QUIET, e.afrom + AUTO_MAX - now)));
  }
  // D4: the open note is being left (or, with `stay`, may be about to be).
  function flushOpen(stay) {
    if (!E || !E.id || E.dead || !autosaveOn()) return;
    foldPed(stay);
    autoSave(E);
  }
  // What the next page waits for before it reads: null when nothing is
  // being saved.
  function settling() {
    const tails = [...CHAINS.values()].filter((c) => c.busy).map((c) => c.tail);
    return tails.length ? Promise.race([Promise.all(tails), new Promise((ok) => { setTimeout(ok, LEAVE_WAIT); })]) : null;
  }
  // D6: delete, merge, replace, move. Runs behind whatever is being saved
  // for the notes involved; the open note's own unsent autosave is dropped.
  // `ok(r)` says whether the notes changed — then nothing older may follow.
  function alone(ids, op, ok) {
    const list = [...new Set(ids.filter(Boolean))];
    const e = E && list.includes(E.id) ? E : null;
    if (e) { clearTimeout(e.at); e.at = 0; e.afrom = 0; e.hold = true; }
    list.forEach((id) => { chain(id).op += 1; });
    return inChain(list, async () => {
      try {
        const r = await op();
        if (ok(r)) {
          list.forEach((id) => { chain(id).failed = null; });
          if (e) e.dead = true;
          paintFailed();
        }
        return r;
      } finally {
        list.forEach((id) => { chain(id).op -= 1; });
        if (e) { e.hold = false; e.sig = null; if (E === e) autoWatch(); }
      }
    });
  }
  // D7: one message for every save that failed, until it is retried,
  // overtaken by a newer save of the same note, or dismissed.
  const failEl = document.createElement('div');
  failEl.className = 'toast act savefail';
  failEl.id = 'savefail';
  failEl.setAttribute('role', 'alert');
  function paintFailed() {
    const f = [...CHAINS.values()].map((c) => c.failed).filter(Boolean);
    failEl.classList.toggle('on', f.length > 0);
    if (!f.length) { failEl.innerHTML = ''; return; }
    const more = f.length > 1 ? ` and ${f.length - 1} more were` : ' was';
    failEl.innerHTML = `<span>“${esc(f[f.length - 1].name)}”${more} not saved</span><button data-act="save-retry">Retry</button><button data-act="save-drop" aria-label="Dismiss">${ic('x')}</button>`;
  }
  function retryFailed() {
    CHAINS.forEach((c, id) => {
      const f = c.failed;
      if (!f) return;
      inChain([id], async () => {
        if (c.failed !== f) return; // a newer save got there first
        const r = await sendAuto(f.e, E === f.e ? autoBody(f.e) : f.body);
        toast(r.status === 200 ? `Saved “${f.name}”` : errMsg(r, 'Could not save'));
      }).catch((err) => console.error(err));
    });
  }
  // The page is going away. A save whose turn has not come may never get
  // one, so it is sent beside the running one — but never beside an
  // operation that is changing the note.
  function flushPage() {
    flushOpen(true);
    WAITING.forEach((e) => {
      const c = chain(e.id);
      if (c.busy > 1 && !c.op && !e.dead && outstanding(e)) sendPatch(e.id, autoBody(e));
    });
  }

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
    b.classList.toggle('clean', !isDirty());
    b.innerHTML = saveLabel();
  }
  const saveLabel = () => (E.id && chain(E.id).auto ? 'Saving…' : isDirty() ? '<span class="dirty"></span>Save' : 'Saved');
  // `auto`: not the operator's doing (the automatic Continue, the empty-sense
  // sweep), so it does not start autosave (D5).
  function afterEdit(auto) {
    if (!auto && E) E.armed = true;
    refreshMarkers(); refreshSave(); checkIdentical(); autoWatch();
  }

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
  // SM26/SM29/SM30: a Settings dialect list (`ipa` or `audio`), its order
  // and on/off. An off dialect is neither drawn nor picked; smia takes no
  // dialect filter, so "not requested" means filtered out of its answer
  // before anything reads it.
  function dialectList(section) {
    const d = ((settings()[section] || {}).dialects) || ((DEFAULT_SETTINGS[section] || {}).dialects) || { order: [], disabled: [] };
    return { order: d.order || [], disabled: d.disabled || [] };
  }
  const enabledDialects = (section) => { const d = dialectList(section); return d.order.filter((x) => !d.disabled.includes(x)); };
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
    return hw; // exactly as smia wrote it, article included (`en tank`)
  }
  const atStage1 = (kind) => !!(E && E.s1q && E.s1q[kind] !== undefined);
  function defaultQuery(kind) {
    const f = E.f;
    if (atStage1(kind)) return E.s1q[kind];
    if (kind === 'inflections') return f.headword.trim() || f.text.trim();
    if (kind === 'pos') return f.headword.trim() || f.text.trim();
    if (HEADWORD_KINDS.includes(kind) && typeHas('headword')) return agreedQuery();
    if (kind === 'audio') return audioTextQuery(f.text.trim());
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
    const eL = E;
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
    // `pos` asks WHICH part of speech, so it sends no hint of its own.
    const fields = kind === 'pos' ? { query: q, lang } : { query: q, lang, ...posHint };
    const r = await enrich(API_KIND[kind], p, fields, force);
    if (r.status !== 200 || !r.body) return { list: [], error: errMsg(r, 'Lookup failed') };
    const b = r.body;
    const cs = Array.isArray(b.candidates) ? b.candidates : [];
    // NA5: smia's spelling variants (QF4) become the editor's chips.
    if ((kind === 'definitions' || kind === 'inflections') && E === eL) addSvar(cs);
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
    // SM26 (ipa-afterfixes): {ipa, dialect, place?, pos?: [..], partial?}.
    // smia assembles a phrase itself now; a partial one carries `…`. The
    // value is shown and stored without `/…/` delimiters.
    if (kind === 'ipa') {
      return {
        list: cs.map((c) => {
          const v = String(c.ipa || c.phonemic || c.phonetic || '').trim().replace(/^[/[]\s*|\s*[/\]]$/g, '');
          return { v, provider: p, dialect: c.dialect || 'standard', place: c.place || '', pos: Array.isArray(c.pos) ? c.pos : [], partial: !!c.partial || v.includes('…') };
        }).filter((c) => c.v),
      };
    }
    // SM36: smia's `/expressions` candidates {expression, pos?, audio?,
    // definitions: [sense]} — a sense as in /definitions, `labels` kept for
    // the popup's faint picking aid only (never copied, SM24/SM37).
    if (kind === 'expressions') {
      return {
        list: cs.filter((c) => c && String(c.expression || '').trim()).map((c, i) => ({
          id: `${p}-${i}`, provider: p, text: String(c.expression).trim(), pos: typeof c.pos === 'string' ? c.pos : (Array.isArray(c.pos) ? c.pos[0] || '' : ''), audio: c.audio === true,
          senses: (c.definitions || []).map((x) => ({
            def: { ...(x.definition || {}) }, complement: x.complement || '', labels: Array.isArray(x.labels) ? x.labels : [],
            examples: (x.examples || []).filter((ex) => ex && ex.nb).map((ex) => ({ ...ex })),
          })),
        })),
      };
    }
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
    // SM27 (tts-afterfixes): {transcript, sha256 | audio:true, dialect?,
    // place?, voice?, senses?: [..], pos?: [..]} — no `context`, no
    // `gender`. An exact recording has `sha256`; a SUPERSET (a longer phrase
    // holding the query) has `audio: true` and no bytes until it is asked
    // for by its own transcript (SM28). A speaker without a dialect is
    // `unassigned`.
    if (kind === 'audio') {
      // NA4: a superset row also knows which of ITS speaker's takes of that
      // transcript it is (`occ`), so two takes from one place resolve to two
      // recordings, in smia's order — never to another speaker's.
      const seenSup = {};
      return {
        list: cs.filter((c) => c.sha256 || c.audio === true).map((c) => {
          const row = {
            sha: c.sha256 || null, sup: !c.sha256, provider: p,
            v: String(c.transcript || q),
            pos: Array.isArray(c.pos) ? c.pos : [], senses: Array.isArray(c.senses) ? c.senses : [],
            dialect: c.dialect || UNASSIGNED, place: c.place || '', voice: c.voice || '',
          };
          if (row.sup) { const k = `${row.v.trim().toLowerCase()}|${audSpeaker(row)}`; row.occ = seenSup[k] || 0; seenSup[k] = row.occ + 1; }
          return row;
        }),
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
    const targets = opts.only ? [opts.only] : enabledFor(kind);
    if (!opts.only) st.fetched = true;
    // SM30/SM-D12: the audio sheet's links come from ONE `/links` call with
    // no provider; stabbur orders and switches them by the links list.
    if (kind === 'audio' && !opts.only) fetchLinks(st, st.q.trim(), e0);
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
        if (kind === 'expressions') xDataChanged();
      })();
      st.W[p] = task;
      return task;
    });
    scheduleRender();
    await Promise.all(tasks);
    return st;
  }
  async function fetchLinks(st, q, e0) {
    if (!kindProviders('audio').links.length || !q) { st.L = null; return; }
    const L = st.L = { loading: true, q, links: [] };
    const r = await api('/api/enrich/links', jsonReq('POST', { query: q, lang: smiaLang(E.f.source_lang) }));
    if (E !== e0 || st.L !== L) return;
    st.L = { loading: false, q, links: r.status === 200 && r.body && Array.isArray(r.body.links) ? r.body.links : [], error: r.status === 200 ? null : errMsg(r, 'Lookup failed') };
    scheduleRender();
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
      // PN1: the label is never cut off the sheet — CSS truncates it with
      // `…` and the full text stands in `title` for a hover (desktop) or a
      // long-press (phone, see the `pointerdown` delegate below).
      .map(([k, v]) => `<tr><th title="${esc(shapeLabel(k))}">${esc(shapeLabel(k))}</th><td>${esc(v)}</td></tr>`).join('');
    return `<div class="cd inf"><div class="v"><b>${esc(c.hw)}${c.pos ? `<span class="pm">${esc(POSAB[c.pos] || c.pos)}</span>` : ''}</b><table class="mt">${rows}</table></div><button class="use ${u ? 'done' : ''}" data-act="g-pick" data-v="${i}" aria-pressed="${u}">${u ? 'Used' : 'Use'}</button></div>`;
  }
  function gateHtml() {
    const G = E.gate;
    let body;
    if (G.mode === 'pick') {
      const own = G.cands.map((c, i) => [c, i]).filter(([c]) => c.note);
      const smia = G.cands.map((c, i) => [c, i]).filter(([c]) => !c.note);
      const st = gateStale();
      const qm = (name) => (name === 'smia' && G.query ? `<span class="q${st ? ' stale' : ''}" data-gq title="${st ? 'the list is older than the text — press ↻ to re-ask' : 'the query smia answered'}">for “${esc(G.query)}”</span>` : '');
      const box = (name, rows, extra = '') => `<div class="prv"><div class="prvh">${name}${qm(name)}<span class="sp"></span><span class="c">${G.loading && !own.length && name === 'smia' ? '…' : `${rows.length} result${rows.length === 1 ? '' : 's'}`}</span></div>${rows.map(([c, i]) => gateRow(c, i)).join('')}${extra}</div>`;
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
    const rr = G.mode === 'pick'
      ? `<button class="hold rerun${G.loading ? ' spin' : ''}${gateStale() ? ' sug' : ''}" data-act="g-rerun" ${G.loading ? 'disabled' : ''} aria-label="Ask smia again for the text as it reads now" title="${G.loading ? 'asking smia…' : `ask again for “${esc(E.f.text.trim())}”`}">${ic('rerun')}</button>` : '';
    const ps = G.run ? `<button class="hold" data-act="g-stop" aria-label="Stop countdown" title="Stop countdown">${ic('pause')}</button>` : '';
    return `<div class="gate" role="group" aria-label="Inflection gate">${body}<div class="gf">${side}<span class="sp"></span>${rr}${ps}<button class="go" data-act="g-agree">${gateRing()}Continue <kbd>↵</kbd></button></div></div>`;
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
    <div class="f">${lab('Headword', null, 'f_headword')}<input class="in${E.hwFlash ? ' flash' : ''}" id="f_headword" data-f="headword" value="${esc(f.headword)}" placeholder="dictionary form" spellcheck="false"></div>
    <div class="f">${lab('Part of speech', sp ? 'pos' : null)}
      ${custom ? `<input class="in" id="f_posc" data-f="posc" value="${esc(f.pos)}" placeholder="custom part of speech" aria-label="Custom part of speech">`
    : pickBtn('pos', `<span>${f.pos ? esc(f.pos) : '—'}</span>${ic('caret')}`, `selbtn${f.pos ? '' : ' none'}`)}</div>
    <div class="f">${lab('Paradigm', sp && shape ? 'inflections' : null)}
      ${shape ? `<div class="para">${shape.map(([k, l], i) => `<div class="f"><span class="k">${esc(l)}</span><input class="in" id="f_inf${i}" aria-label="${esc(l)}" data-f="infl" data-k="${esc(k)}" value="${esc(f.inflections[k] || '')}"></div>`).join('')}</div>`
    : `<div class="nopara">${f.pos ? `No paradigm for ${esc(f.pos)}` : 'Choose a part of speech to see its paradigm'}</div>`}</div>
    ${variantsHtml()}`;
  }
  /* ------------------------------------ alternative spellings (NA5) -- */
  // notes-additional-features NA5 / D175, mockups/spelling-variants.html v2:
  // optional Alternative spelling blocks under the main paradigm, each a
  // headword, its own ✨ (/inflections for that spelling) and its own
  // paradigm in the main one's slots. Part of speech, senses, IPA and audio
  // stay note-level and describe the primary spelling.
  const bareSp = (x) => String(x || '').trim().replace(/^å\s+/i, '').toLowerCase();
  // smia's spellings (QF4: ordbokene /definitions `variants`, and Ordbank
  // /inflections' if it carries them) not yet used as the headword or a
  // variant — no extra lookup is ever made only for chips.
  function variantChips() {
    const f = E.f;
    const used = new Set([bareSp(f.headword || f.text), ...f.variants.map((v) => bareSp(v.headword))]);
    return (E.svar || []).filter((v) => !used.has(bareSp(v)));
  }
  function variantsHtml() {
    const f = E.f; const shape = SHAPES[f.pos];
    const blocks = f.variants.map((v, i) => {
      const empty = !Object.values(v.inflections || {}).some(hasText);
      return `<div class="alt${E.vFresh === i ? ' new' : ''}">
      <div class="f"><div class="fl"><label for="f_vhw${i}">Alternative spelling</label><span class="grow"></span>
        <button class="ha" data-act="v-swap" data-v="${i}" aria-label="Make primary" title="Make primary">${ic('swap')}</button>
        <button class="ha del" data-act="v-rm" data-v="${i}" aria-label="Remove alternative spelling" title="Remove">${ic('x')}</button>
        <button class="sg ${E.vSpin === i ? 'spin' : ''}" data-act="v-fill" data-v="${i}" aria-label="Suggest inflections for this spelling" title="Suggest inflections">${ic('spark')}${empty && v.headword.trim() ? '<b>1</b>' : ''}</button></div>
        <input class="in" id="f_vhw${i}" data-f="vhw" data-i="${i}" value="${esc(v.headword)}" placeholder="dictionary form" spellcheck="false"></div>
      ${shape ? `<div class="para">${shape.map(([k, l]) => `<div class="f"><span class="k">${esc(l)}</span><input class="in" data-f="vinf" data-i="${i}" data-k="${esc(k)}" aria-label="${esc(l)}" value="${esc(v.inflections[k] || '')}"></div>`).join('')}</div>` : ''}
    </div>`;
    }).join('');
    const chips = variantChips();
    // Desktop: the row is quiet (hover-revealed) unless no block exists yet
    // and smia offered chips. The phone always shows it (ui.css).
    const quiet = f.variants.length || !chips.length;
    E.vFresh = null;
    return `${blocks}<div class="addrow${quiet ? ' quiet' : ''}"><button class="addb" data-act="v-add">${ic('plus')}Alternative spelling</button>${chips.map((c) => `<button class="ch dash" data-act="v-chip" data-v="${esc(c)}">${esc(c)}</button>`).join('')}</div>`;
  }
  // The verb's own prefix shape: `å <chip>` when the headword has `å`.
  const spPrefix = () => (/^å\s/i.test((E.f.headword || E.f.text).trim()) ? 'å ' : '');
  function addSvar(cs) {
    const list = E.svar || (E.svar = []);
    let added = false;
    cs.forEach((c) => (Array.isArray(c && c.variants) ? c.variants : []).forEach((v) => {
      const t = String(v || '').trim();
      if (t && !list.some((x) => bareSp(x) === bareSp(t))) { list.push(t); added = true; }
    }));
    if (added) scheduleRender();
  }
  // A block's ✨: /inflections for that spelling, the inflection providers
  // in the operator's order, the first answer whose part of speech is the
  // note's (else the first with a paradigm). Fills the block's paradigm.
  async function fillVariant(i) {
    const v = E.f.variants[i];
    if (!v || !v.headword.trim()) { toast('Type the spelling first'); return; }
    const e0 = E; const hw = v.headword.trim();
    E.vSpin = i; render();
    const lang = smiaLang(E.f.source_lang);
    const posHint = E.f.pos && POS.includes(E.f.pos) ? { pos: E.f.pos } : {};
    // A provider may answer a spelling with its main lemma's paradigm
    // (`lyge` -> `lyve`): an answer for THIS spelling wins, from whichever
    // provider in order has one; only then the first usable answer.
    let hit = null; let fallback = null;
    for (const p of enabledFor('inflections')) {
      const r = await enrich('inflections', p, { query: hw, lang, ...posHint }, false);
      if (E !== e0) return;
      const cs = r.status === 200 && r.body && Array.isArray(r.body.candidates) ? r.body.candidates.filter((c) => c && c.paradigm && Object.keys(c.paradigm).length) : [];
      addSvar(cs);
      const posOk = cs.filter((c) => !E.f.pos || canonicalPos(c.pos) === E.f.pos);
      const own = posOk.find((c) => bareSp(c.headword) === bareSp(hw) || bareSp(c.paradigm.infinitiv) === bareSp(hw));
      if (own) { hit = { ...own, prov: p }; break; }
      if (!fallback && (posOk[0] || cs[0])) fallback = { ...(posOk[0] || cs[0]), prov: p };
    }
    hit = hit || fallback;
    E.vSpin = null;
    const cur = E.f.variants.indexOf(v);
    if (!hit || cur < 0) { render(); toast(`No paradigm found for “${hw}”`); return; }
    const keys = shapeKeys(E.f.pos);
    const out = {};
    Object.entries(hit.paradigm).forEach(([k, x]) => { if (!keys.length || keys.includes(k)) out[k] = String(x); });
    v.inflections = out;
    E.vFresh = cur;
    render(); afterEdit();
    toast(`${Object.keys(out).length} form${Object.keys(out).length === 1 ? '' : 's'} filled from ${hit.prov}`);
  }
  // Make primary: headword + paradigm change places with the block's, and
  // nothing else. The headword-keyed sheets that were already asked re-ask
  // for the new primary, so their ✨ counts follow it.
  function swapVariant(i) {
    const v = E.f.variants[i];
    if (!v) return;
    sSnap(true);
    const hw = E.f.headword; const infl = E.f.inflections;
    E.f.headword = v.headword; E.f.inflections = { ...normInfl(v.inflections) };
    E.f.variants[i] = { headword: hw, inflections: { ...infl } };
    E.shapeSeen = E.f.pos;
    E.vFresh = i; E.hwFlash = true;
    ['inflections', 'pos', ...HEADWORD_KINDS].forEach((k) => { if (E.cands[k] && E.cands[k].fetched) kindState(k); });
    render(); afterEdit();
    E.hwFlash = false;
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
    return `<div class="f">${lab('Pronunciation · IPA', 'ipa', 'f_ipa')}${pending('ipa', 1, !hasText(f.transcription)) || `<input class="in ipa" id="f_ipa" data-f="ipa" value="${esc(f.transcription)}" spellcheck="false">`}</div>`;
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
  // SR1: `d[l]` is a list of pills now, never a joined string.
  const hasL = (d, l) => !!d && Array.isArray(d[l]) && d[l].length > 0;
  // Every language key a definition carries is drawn (a migrated `fr` line
  // included), the three standard ones first.
  const defLangs = (d) => [...SENSE_LANGS, ...Object.keys(d || {}).filter((l) => !SENSE_LANGS.includes(l))];
  const senseHead = (d) => {
    const l = defLangs(d).find((k) => hasL(d, k));
    return l ? [l, d[l]] : ['nb', []];
  };
  // A plain-text rendering of a sense's head, for menus and other spots that
  // still want one string (the pills themselves render separately).
  const headText = (d) => senseHead(d)[1].join(', ');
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
  // SR7 (replaces SM21's " / " join): a missing language is filled; one
  // already present gains only the pills not already equal (SR1/pillKey) to
  // one there — never a joined string. Examples are appended; the
  // complement is kept, else taken from the incoming sense. Labels never
  // travel. Shared by the sheet's merge, Prefill's fold (SR8) and drag.
  function unionPills(cur, incoming) {
    const arr = Array.isArray(cur) ? [...cur] : [];
    const keys = new Set(arr.map(pillKey));
    let changed = false;
    (incoming || []).forEach((p) => {
      const t = String(p ?? '').trim(); if (!t) return;
      const k = pillKey(t);
      if (keys.has(k)) return;
      keys.add(k); arr.push(t); changed = true;
    });
    return { arr, changed };
  }
  function mergeInto(c, item) {
    const langs = []; const from = c.examples.length;
    defLangs(item.def).forEach((l) => {
      if (!hasL(item.def, l)) return;
      const r = unionPills(c.definition[l], item.def[l]);
      if (r.changed || !c.definition[l]) { c.definition[l] = r.arr; if (r.changed) langs.push(l); }
    });
    if (item.complement && !hasText(c.complement)) c.complement = item.complement;
    // SM21: examples are appended; only an exact {nb, en, de} duplicate is
    // dropped (one differing in case or in a translation is kept).
    (item.examples || []).forEach((e) => {
      const same = (x) => ['nb', 'en', 'de'].every((l) => String(x[l] || '') === String(e[l] || ''));
      if (!c.examples.some(same)) c.examples.push({ ...e });
    });
    return { id: c._id, langs, ex: from };
  }
  function newSense(item, at) {
    const c = { _id: nextSid(), definition: {}, examples: (item.examples || []).map((e) => ({ ...e })) };
    if (item.complement) c.complement = item.complement;
    if (item.provider) c.provider = item.provider;
    defLangs(item.def).forEach((l) => { if (item.def && Array.isArray(item.def[l]) && item.def[l].length) c.definition[l] = [...item.def[l]]; });
    E.f.senses.splice(at == null ? E.f.senses.length : at, 0, c);
    return c;
  }
  function delSense(id) {
    E.f.senses = E.f.senses.filter((c) => c._id !== id);
    Object.keys(E.sx.used).forEach((k) => { if (E.sx.used[k] === id) delete E.sx.used[k]; });
    Object.keys(E.sx.bind).forEach((k) => { if (E.sx.bind[k] === id) delete E.sx.bind[k]; });
  }
  // stabbur-refurbishing-fixes D8: a sense is EMPTY when no language holds a
  // pill (a blank pill counts as none) and it has no examples. A complement
  // or a provider does not keep it alive; an examples-only sense (SM10) is
  // kept. The server applies the same rule in `_clean_senses`.
  const senseEmpty = (c) => !SENSE_LANGS.concat(Object.keys(c.definition || {})).some((l) => Array.isArray((c.definition || {})[l]) && c.definition[l].some((t) => String(t ?? '').trim()))
    && !(c.examples || []).length;
  // Live removal, run on every render: every empty sense goes, except the
  // one the operator is working in — the row holding the pill editor
  // (`E.sx.edit`) or the last pointer/focus (`E.sx.hold`), which waits until
  // focus leaves it, so delete-then-retype a pill never loses the row. No
  // undo step of its own: the gesture that emptied the sense took one.
  function sSweep() {
    if (!E || !E.sx || !Array.isArray(E.f.senses)) return false;
    const keep = new Set([E.sx.hold, E.sx.edit && E.sx.edit.c].filter(Boolean));
    const gone = E.f.senses.filter((c) => !keep.has(c._id) && senseEmpty(c)).map((c) => c._id);
    gone.forEach(delSense);
    return gone.length > 0;
  }
  // The examples of one owner: a sense's id, or `tray` for Unsorted.
  const exList = (owner) => (owner === 'tray' ? E.f.unsorted_examples : (sCard(owner) || { examples: [] }).examples);
  const takeEx = (from, j) => exList(from).splice(j, 1)[0];
  // note-autosave-and-sense-layout D9: an example moves within its own list.
  // Checked before `sSnap`, so a move to where it already is costs neither
  // an undo step nor the redo stack.
  function moveEx(owner, from, to) {
    const list = exList(owner);
    if (from === to || !list[from] || to < 0 || to >= list.length) return false;
    sSnap();
    list.splice(to, 0, list.splice(from, 1)[0]);
    toastUndo(to < from ? 'Moved up' : 'Moved down');
    return true;
  }
  // SR4: a capped undo/redo STACK, not a single snapshot. `sSnap` pushes the
  // state BEFORE a change; a gesture that turns out to be a no-op pops its
  // own snapshot back off (`E.sx.undo.pop()`) rather than leaving a dead step.
  const SX_CAP = 50;
  // NA5: the alternative spelling blocks ride on the same stack (× is an
  // ordinary edit undo covers); a Make primary step also carries the main
  // headword and paradigm it exchanged (`word`).
  function sSnapshotNow(word) {
    return JSON.stringify({ senses: E.f.senses, ux: E.f.unsorted_examples, used: E.sx.used, bind: E.sx.bind, variants: E.f.variants, ...(word ? { word: { headword: E.f.headword, inflections: E.f.inflections } } : {}) });
  }
  function sRestore(u) {
    E.f.senses = u.senses; E.f.unsorted_examples = u.ux; E.sx.used = u.used; E.sx.bind = u.bind || {};
    if (u.variants) E.f.variants = u.variants;
    if (u.word) { E.f.headword = u.word.headword; E.f.inflections = u.word.inflections; E.shapeSeen = E.f.pos; }
  }
  function sSnap(word) {
    E.sx.undo.push(sSnapshotNow(word));
    if (E.sx.undo.length > SX_CAP) E.sx.undo.shift();
    E.sx.redo = [];
  }
  function sUndo() {
    if (!E || !E.sx.undo.length) return;
    const u = JSON.parse(E.sx.undo.pop());
    E.sx.redo.push(sSnapshotNow(!!u.word));
    if (E.sx.redo.length > SX_CAP) E.sx.redo.shift();
    sRestore(u);
    E.sx.flash = null; E.sx.edit = null;
    toast('Undone');
  }
  function sRedo() {
    if (!E || !E.sx.redo.length) return;
    const u = JSON.parse(E.sx.redo.pop());
    E.sx.undo.push(sSnapshotNow(!!u.word));
    if (E.sx.undo.length > SX_CAP) E.sx.undo.shift();
    sRestore(u);
    E.sx.flash = null; E.sx.edit = null;
    toast('Redone');
  }
  let flashT = 0;
  function sFlash(f) {
    E.sx.flash = f;
    clearTimeout(flashT);
    const e0 = E;
    flashT = setTimeout(() => { if (E === e0) { E.sx.flash = null; scheduleRender(); } }, 2900);
  }
  function placeExample(ex, target) {
    if (target.k === 'tray') { E.f.unsorted_examples.push(ex); return 'tray'; }
    if (target.k === 'gap') { const c = newSense({ def: {}, examples: [ex] }, +target.a); E.sx.open[c._id] = true; return c._id; }
    const c = sCard(target.a); c.examples.push(ex); E.sx.open[c._id] = true; return c._id;
  }
  // One gesture, from a click (Use menu, ⋯ menus) or a drop: `d` is what
  // moves (`sug`, `card`, `pill`, `splitlang`, `ex`, `sugex`, `rl`, `rex`),
  // `z` where (`card:<id>`, `gap:<index>`, `tray`).
  function sPerform(d, z) {
    const cut = z.indexOf(':');
    const zk = cut < 0 ? z : z.slice(0, cut); const zv = cut < 0 ? '' : z.slice(cut + 1);
    // D7: no abandoned gesture is silent — each says what was not applied.
    if (zk === 'card' && !sCard(zv)) { toast('That sense no longer exists — nothing was added or moved'); return; }
    if (zk === 'row') {
      const [owner, j, side] = zv.split(':');
      if (moveEx(owner, +d.b, exDropAt(+d.b, +j, side))) afterEdit();
      return;
    }
    const abandon = (msg) => { E.sx.undo.pop(); toast(msg); };
    sSnap();
    if (d.kind === 'sug') {
      const it = d.pay !== undefined ? d.pay : resolveTake('sug', d.a);
      if (!it) { abandon('That suggestion is no longer in the list — nothing added'); return; }
      if (zk === 'card') {
        const c = sCard(zv); const f = mergeInto(c, it);
        E.sx.used[d.a] = c._id; E.sx.open[c._id] = true; sFlash(f);
        toastUndo(`Merged into ${circ(sIdx(c._id) + 1)}`);
      } else {
        const c = newSense(it, +zv);
        E.sx.used[d.a] = c._id; sFlash({ id: c._id, langs: [], ex: 99 });
        toastUndo(`Added ${circ(sIdx(c._id) + 1)}`);
      }
    } else if (d.kind === 'card') {
      const from = sIdx(d.a); let to = +zv;
      if (from < to) to -= 1;
      if (from === to) { abandon(`${circ(from + 1)} is already there — nothing moved`); return; }
      const [c] = E.f.senses.splice(from, 1); E.f.senses.splice(to, 0, c);
      toastUndo(`Moved to ${circ(to + 1)}`);
    } else if (d.kind === 'pill') {
      // SR3: drag a pill onto a sense (or its own-language line, which is
      // the same drop zone) joins that language; into a gap splits it out.
      const src = sCard(d.c);
      const arr = src && src.definition[d.l]; const txt = arr && arr[d.i];
      if (txt == null) { abandon('That pill is gone — nothing moved'); return; }
      arr.splice(d.i, 1);
      if (!arr.length) delete src.definition[d.l];
      if (zk === 'gap') {
        const c = newSense({ def: { [d.l]: [txt] } }, +zv); E.sx.open[c._id] = true; sFlash({ id: c._id, langs: [d.l], ex: 99 });
        toastUndo(`Split into ${circ(sIdx(c._id) + 1)}`);
      } else {
        const c = sCard(zv); const r = unionPills(c.definition[d.l], [txt]); c.definition[d.l] = r.arr;
        E.sx.open[c._id] = true; sFlash({ id: c._id, langs: [d.l], ex: 99 });
        toastUndo(`${d.l.toUpperCase()} → ${circ(sIdx(c._id) + 1)}`);
      }
    } else if (d.kind === 'splitlang') {
      // A sense menu's "Split LANG out": every pill of one language moves to
      // a new sense (the sense menu only ever targets a gap).
      const src = sCard(d.c); const arr = src.definition[d.l];
      if (!arr) { abandon(`No ${String(d.l).toUpperCase()} pills to split out — nothing changed`); return; }
      delete src.definition[d.l];
      const c = newSense({ def: { [d.l]: arr } }, +zv); E.sx.open[c._id] = true; sFlash({ id: c._id, langs: [d.l], ex: 99 });
      toastUndo(`Split into ${circ(sIdx(c._id) + 1)}`);
    } else if (d.kind === 'ex') {
      const e = takeEx(d.a, +d.b);
      const dest = placeExample(e, zk === 'tray' ? { k: 'tray' } : zk === 'gap' ? { k: 'gap', a: zv } : { k: 'card', a: zv });
      toastUndo(dest === 'tray' ? 'Example → Unsorted' : `Example → ${circ(sIdx(dest) + 1)}`);
    } else if (d.kind === 'sugex') {
      // SR5: one suggestion example, pulled alone.
      const it = d.pay !== undefined ? d.pay : resolveTake('sugex', d.key);
      if (!it) { abandon('That example is no longer in the list — nothing added'); return; }
      const dest = placeExample({ ...it.ex }, zk === 'tray' ? { k: 'tray' } : zk === 'gap' ? { k: 'gap', a: zv } : { k: 'card', a: zv });
      E.sx.used[`${d.kind}:${d.key}`] = dest;
      toastUndo(dest === 'tray' ? 'Example → Unsorted' : `Example → ${circ(sIdx(dest) + 1)}`);
    } else if (d.kind === 'rl' || d.kind === 'rex') {
      // D3: a Related-drawer pull carries the drawer sense's pills and a
      // complement; the destination decides the shape.
      const it = d.pay !== undefined ? d.pay : resolveTake(d.kind, d.key);
      if (!it) { abandon('That expression is no longer in the list — nothing added'); return; }
      let tk = zk; let tv = zv; let redirected = false;
      let bound = E.sx.bind[it.bk]; if (bound && !sCard(bound)) bound = null;
      if (tk === 'tray' && !it.ex) { abandon('A sense line has no example — nothing added to Unsorted'); return; }
      if (!it.ex && !Object.keys(it.def).length) { abandon('That sense line has no definitions — nothing added'); return; }
      if (tk === 'gap' && bound) { tk = 'card'; tv = bound; redirected = true; }
      if (tk === 'card' && tv === bound) redirected = true;
      const usedKey = `${d.kind}:${d.key}`;
      if (tk === 'tray') {
        E.f.unsorted_examples.push({ ...it.ex }); E.sx.used[usedKey] = 'tray';
        toastUndo('Example → Unsorted');
      } else if (tk === 'gap') {
        const c = newSense({ def: it.def, complement: it.complement, examples: it.ex ? [{ ...it.ex }] : [] }, +tv);
        E.sx.open[c._id] = true; E.sx.used[usedKey] = c._id; E.sx.bind[it.bk] = c._id;
        sFlash({ id: c._id, langs: [], ex: 99 });
        toastUndo(`Added ${circ(sIdx(c._id) + 1)}`);
      } else {
        // A merge never carries a complement across: the target keeps its own.
        const c = sCard(tv); const f = mergeInto(c, { def: it.def, examples: it.ex ? [{ ...it.ex }] : [] });
        E.sx.open[c._id] = true; E.sx.used[usedKey] = c._id; sFlash(f);
        const n = circ(sIdx(c._id) + 1);
        toastUndo(redirected ? `Appended to ${n} — the sense this expression already made` : `Merged into ${n}`);
      }
    }
    afterEdit();
  }
  // SR5/SR6: resolve one pulled item (a suggestion's own example, or a
  // Related candidate's sense line / example). Superseded in part by
  // stabbur-refurbishing-fixes: a drawer pull no longer becomes a flat
  // `{nb, en?, de?}` example (see resolveTake).
  // `key` is the suffix carried by data-dg/data-v after the kind: `sugex`
  // is `<sugId>:<exIndex>`; `rl`/`rex` are `<rowKey>:<lineIndex>[:<exIndex>]`
  // where `rowKey` resolves through `xUnion` (xRow's own grouping key, SM36
  // for Provider rows, SR10's variant groups for Expression rows).
  // A candidate example carries internal bookkeeping (`id`, from xSense's
  // `xe${++xSeq}` tagging) that must never reach a stored note — pulling
  // one into a sense or Unsorted keeps only the saved shape.
  function stripPullId(ex) {
    const { id, ...rest } = ex;
    return rest;
  }
  // stabbur-refurbishing-fixes D7: a take's payload is resolved ONCE, when
  // the gesture begins (a destination menu opening, a drag starting), and
  // the commit applies what was resolved. Candidate ids are positional and
  // every provider answer reassigns them, so resolving at commit voided — or
  // silently swapped — the take whenever a lookup landed mid-gesture. The
  // key survives only for the `Used` mark, which may go stale.
  //   sug   → the kept suggestion sense (def, complement, examples, …)
  //   sugex → { ex }
  //   rl/rex → { kind, def, complement, ex?, bk } — a drawer sense line's
  //           pills per language (D3/D4: never a parenthesised string)
  function resolveTake(kind, key) {
    const clone = (v) => JSON.parse(JSON.stringify(v));
    if (kind === 'sug') { const raw = sugById(key); return raw ? clone(keptSug(raw)) : null; }
    if (kind === 'sugex') {
      const [sid, ji] = key.split(':');
      const raw = sugById(sid); if (!raw) return null;
      const ex = (keptSug(raw).examples || [])[+ji];
      return ex ? { ex: stripPullId(clone(ex)) } : null;
    }
    if (kind !== 'rl' && kind !== 'rex') return null;
    const n = kind === 'rex' ? 2 : 1;
    const parts = key.split(':'); const lineIdx = +parts[parts.length - n];
    const rowKey = parts.slice(0, parts.length - n).join(':');
    const u = xUnion(rowKey); const line = u && u.senses[lineIdx];
    if (!line) return null;
    let ex = null;
    if (kind === 'rex') { const e = line.examples[+parts[parts.length - 1]]; if (!e) return null; ex = stripPullId(clone(e)); }
    const def = {};
    defLangs(line.def).forEach((l) => { if (hasL(line.def, l)) { const pl = line.def[l].map((t) => String(t).trim()).filter(Boolean); if (pl.length) def[l] = pl; } });
    // D3: the expression's words beyond the note's headword are the form
    // THIS note takes (`samle seg` − `å samle` → `seg`) and beat the drawer
    // sense's own complement.
    const lo = xLeftover(u.text);
    return { kind, def, complement: lo || line.complement || '', ex, bk: xBindKey(u.text, line), label: ex ? ex.nb : u.text };
  }
  function xLeftover(text) {
    const norm = (w) => w.toLowerCase().replace(/^[^\p{L}]+|[^\p{L}]+$/gu, '');
    const hw = new Set(String(E.f.headword || E.f.text || '').split(/\s+/).map(norm).filter((w) => w && w !== 'å'));
    const words = String(text || '').split(/\s+/).filter((w) => norm(w) && norm(w) !== 'å');
    // Only a leftover AGAINST the headword: an expression sharing no word
    // with it has none, and the drawer sense's own complement is used.
    if (!words.some((w) => hw.has(norm(w)))) return '';
    return words.filter((w) => !hw.has(norm(w))).join(' ');
  }
  // D3: one drawer sense binds to at most one sense on the note. The key is
  // the expression plus the drawer sense's content, so it holds across the
  // drawer's two groupings and across a refresh. Editor state only.
  const xBindKey = (text, line) => `${identityKey(text)}|${JSON.stringify(line.def || {})}|${line.complement || ''}`;
  // SM19: the sparkle carries the number of unused candidates.
  function unusedSugs() {
    const st = defSt();
    if (!st) return 0;
    return enabledFor('definitions').reduce((a, p) => a + (((st.P[p] && st.P[p].list) || [])
      .filter((x) => !E.sx.used[x.id] && sugHasDef(keptSug(x))).length), 0);
  }
  const sensesSg = () => { const n = unusedSugs(); return `<button class="sg" data-act="sheet" data-kind="definitions" aria-label="Suggest senses" title="Suggest senses">${ic('spark')}${n ? `<b>${n}</b>` : ''}</button>`; };
  // SR3: a pill. Desktop: click to edit inline, drag to merge/split, hover
  // × to delete. Phone: tap opens the action sheet (Edit/Move/Delete), no
  // drag (SM20 stands).
  function pillHtml(c, l, t, i, open) {
    const e = E.sx.edit;
    if (e && e.c === c._id && e.l === l && String(e.i) === String(i)) {
      return `<span class="pi ed" contenteditable="plaintext-only" spellcheck="false" data-ped="${c._id}:${l}:${i}">${esc(t)}</span>`;
    }
    if (!open) return `<span class="pi">${esc(t)}</span>`;
    if (S.vp === 'desktop') {
      return `<span class="pi" data-act="s-pedit" data-c="${c._id}" data-l="${l}" data-i="${i}" draggable="true" data-dg="pill:${c._id}:${l}:${i}">${esc(t)}<button class="px" data-act="s-pdel" data-c="${c._id}" data-l="${l}" data-i="${i}" aria-label="Delete ${esc(t)}">${ic('x')}</button></span>`;
    }
    return `<span class="pi" data-act="s-pmenu" data-c="${c._id}" data-l="${l}" data-i="${i}">${esc(t)}</span>`;
  }
  function lineHtml(c, l, pills, open) {
    const e = E.sx.edit;
    const nw = (e && e.c === c._id && e.l === l && e.i === 'new') ? `<span class="pi ed" contenteditable="plaintext-only" spellcheck="false" data-ped="${c._id}:${l}:new"></span>` : '';
    const add = (open && !nw) ? `<button class="pa" data-act="s-padd" data-c="${c._id}" data-l="${l}" aria-label="Add ${l}">${ic('plus')}</button>` : '';
    return `<span class="pls">${(pills || []).map((t, i) => pillHtml(c, l, t, i, open)).join('')}${nw}${add}</span>`;
  }
  function exRow(x, owner, j, hl) {
    const d = S.vp === 'desktop';
    return `<div class="ex2 ${hl ? 'hl' : ''}" data-drop="row:${owner}:${j}"><span class="eg" ${d ? `draggable="true" data-dg="ex:${owner}:${j}"` : ''}>${d ? ic('drag') : ''}</span>
    <div class="et"><span contenteditable="plaintext-only" spellcheck="false" data-ed="ex:${owner}:${j}">${esc(x.nb)}</span>${SENSE_LANGS.filter((l) => l !== 'nb' && x[l]).map((l) => `<small>${esc(x[l])}</small>`).join('')}</div>
    ${d ? `<button class="x" data-act="s-exdel" data-c="${owner}" data-i="${j}" aria-label="Remove example">${ic('x')}</button>` : `<button class="x" data-act="s-emenu" data-c="${owner}" data-i="${j}" aria-label="Move example">${ic('more')}</button>`}</div>`;
  }
  function senseRow(c, i) {
    const d = S.vp === 'desktop'; const open = !!E.sx.open[c._id];
    const fl = E.sx.flash && E.sx.flash.id === c._id ? E.sx.flash : null;
    const [hl, hp] = senseHead(c.definition);
    // A language is drawn when it HAS pills — or when it is the one being
    // edited right now, which is the only state in which it has none yet.
    //
    // `+ de` on a language with no pills used to do nothing at all, on both
    // viewports: it set `definition.de = []` and put the caret there, but
    // `hasL` is false for an empty array, so the line was never rendered,
    // `lineHtml` never ran, the editable span never existed and `focusPed`
    // found nothing to focus. The `+ de` button stayed, since `miss` asks
    // the same question. Adding a language to a sense that already had
    // pills in it worked, which is what made this look like a phone quirk.
    //
    // The expressions popup (`xSenseRow`) never had the bug — it keys its
    // lines on `s.def[l] != null`, presence rather than content. This keeps
    // the editor's stricter test and adds the one state it was missing, so
    // a language opened and then abandoned still leaves no empty line
    // behind. Nothing is persisted either way: `cleanDefinition` drops a
    // language with no pills on save.
    const editingL = (E.sx.edit && E.sx.edit.c === c._id) ? E.sx.edit.l : null;
    const shown = (l) => hasL(c.definition, l) || l === editingL;
    const others = defLangs(c.definition).filter((l) => l !== hl && shown(l));
    const cpx = (open || hasText(c.complement)) ? `<span class="cpx" contenteditable="plaintext-only" spellcheck="false" data-ed="cpl:${c._id}" data-ph="+ complement" title="Complement">${esc(c.complement || '')}</span>` : '';
    const meta = `<span class="smt">${others.join(' ')}${c.examples.length ? `<b class="exn">+${c.examples.length}</b>` : ''}</span>`;
    let body = '';
    if (open) {
      const lines = others.map((l) => `<div class="tl ${fl && fl.langs.includes(l) ? 'hl' : ''}"><span class="lang">${l}</span>${lineHtml(c, l, c.definition[l], true)}</div>`).join('');
      const miss = SENSE_LANGS.filter((l) => l !== hl && !shown(l));
      body = `<div class="snb">${lines}${miss.length ? `<div class="addl">${miss.map((l) => `<button data-act="s-addlang" data-c="${c._id}" data-l="${l}">+ ${l}</button>`).join('')}</div>` : ''}
      <div class="exl">${c.examples.map((x, j) => exRow(x, c._id, j, fl && j >= fl.ex)).join('')}</div>
      <button class="add" data-act="s-exadd" data-c="${c._id}">+ Example</button></div>`;
    }
    return `<div class="sn ${open ? 'open' : ''} ${fl ? 'flash fading' : ''}" data-drop="card:${c._id}" data-card="${c._id}">
    ${d ? `<span class="gr" draggable="true" data-dg="card:${c._id}" aria-label="Reorder">${ic('drag')}</span>` : ''}
    <div class="snh" data-act="s-exp" data-c="${c._id}"><span class="nn">${i + 1}</span>
      <div class="snt ${fl && fl.langs.includes(hl) ? 'hl' : ''}">${hl !== 'nb' ? `<span class="hl2">${hl}</span>` : ''}${lineHtml(c, hl, hp, open)}${cpx}</div>
      ${meta}<button class="snk" data-act="s-cmenu" data-c="${c._id}" aria-label="Sense actions">${ic('more')}</button></div>
    ${body}</div>`;
  }
  // SR4: an undo/redo pair beside the Senses label, shown once there is
  // history. Deferred decision: capped at 50 entries; opening a sheet is
  // never an undo step.
  function urHtml() {
    if (!E.sx.undo.length && !E.sx.redo.length) return '';
    return `<span class="ur"><button data-act="s-undo" ${E.sx.undo.length ? '' : 'disabled'} aria-label="Undo" title="Undo (Ctrl+Z)">${ic('undo')}</button><button data-act="s-redo" ${E.sx.redo.length ? '' : 'disabled'} aria-label="Redo" title="Redo (Ctrl+Shift+Z)">${ic('redo')}</button></span>`;
  }
  function secSenses() {
    const f = E.f;
    const g = (i) => `<div class="gap" data-drop="gap:${i}"><span>${ic('plus')} New</span></div>`;
    const t = f.unsorted_examples;
    const wait = pending('definitions', 2, !f.senses.length);
    return `<div class="f"><div class="fl"><label>Senses</label>${urHtml()}<span class="grow"></span>${sensesSg()}</div>
    ${wait || `<div class="sns">${g(0)}${f.senses.map((c, i) => senseRow(c, i) + g(i + 1)).join('')}</div>
    <button class="add" data-act="s-add">+ Add sense</button>`}
    ${`<div class="tray ${t.length ? '' : 'empty'}" data-drop="tray"><div class="fl"><label>Unsorted</label><span class="mk">${t.length}</span></div>${t.map((x, j) => exRow(x, 'tray', j)).join('')}</div>`}</div>`;
  }

  /* --------------------------------------------- the Senses sheet (SM19) -- */
  // The existing suggestion sheet, docked to the side on desktop with no
  // scrim (the senses stay visible and accept drops). Grouped by Provider
  // (one box each, as every sheet) or by PoS·gender (SM22).
  // SR5/SR7: pills (not a joined string), and every example — muted,
  // individually takeable — underneath. The row's own Use still offers
  // Add as new / Merge into (SM20).
  function sugRow(x0, mark) {
    const x = keptSug(x0);
    if (!sugHasDef(x)) return '';
    const u = E.sx.used[x.id]; const n = u ? sIdx(u) + 1 : 0; const d = S.vp === 'desktop';
    const pls = defLangs(x.def).filter((l) => hasL(x.def, l))
      .map((l) => `<div class="spl">${l !== 'nb' ? `<span class="hl2">${l}</span>` : ''}${x.def[l].map((t) => `<span class="pi sm">${esc(t)}</span>`).join('')}</div>`).join('');
    // SM24: labels are a picking aid, shown here only.
    const lx = [...x.labels.map(esc), x.complement ? `<span class="c">+ ${esc(x.complement)}</span>` : ''].filter(Boolean).join(' · ');
    const exs = x.examples.map((ex, j) => {
      const k = `sugex:${x.id}:${j}`; const eu = E.sx.used[k]; const en = eu ? (eu === 'tray' ? ic('tray') : circ(sIdx(eu) + 1)) : '';
      return `<div class="sx ${eu ? 'used' : ''}" ${d ? `draggable="true" data-dg="${k}"` : ''}><span>${esc(ex.nb)}</span><button class="use mini ${eu ? 'done' : ''}" data-act="s-exuse" data-v="${k}">${eu ? `Used ${en}` : 'Use'}</button></div>`;
    }).join('');
    // Phone: no drag; tapping the row opens the same action sheet as Use.
    return `<div class="cd sd ${u && n ? 'used' : ''}" ${d ? `draggable="true" data-dg="sug:${x.id}"` : `data-act="s-use" data-s="${esc(x.id)}"`}><div class="v">${mark ? `<span class="pmk">${esc(x.provider)}</span>` : ''}${pls}${lx ? `<small class="lx">${lx}</small>` : ''}${exs ? `<div class="sxl">${exs}</div>` : ''}</div>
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
    // SR11: ✎ query, Provider grouping only — the same per-provider override
    // state (`st.pq`/`st.pqOpen`) and generic pqedit/pqreset/prerun handling
    // the IPA/audio sheets already use.
    const over = st.pq[p] !== undefined && st.pq[p].trim() && st.pq[p].trim() !== st.q.trim();
    const pqb = `<button class="pqb ${over ? 'over' : ''}" data-act="pqedit" data-p="${esc(p)}" title="Query for ${esc(p)} only">${over ? `“${esc(st.pq[p].trim())}”` : `${ic('pen', 's')} query`}</button>`;
    const pqrow = st.pqOpen[p] ? `<div class="pqrow"><input class="in" data-f="pq" data-p="${esc(p)}" value="${esc(st.pq[p] !== undefined ? st.pq[p] : '')}" aria-label="Query for ${esc(p)}" spellcheck="false" placeholder="${esc(st.q)}"><button class="ib" data-act="pqreset" data-p="${esc(p)}" title="Back to the shared query">Reset</button><button class="ib ${R.loading && S.sheet.pspin === p ? 'spin' : ''}" data-act="prerun" data-p="${esc(p)}" aria-label="Run ${esc(p)} again">${ic('rerun')}</button></div>` : '';
    let body = `<div class="prv"><div class="prvh"><span class="n">${pi + 1}</span>${esc(p)}<span class="lgs">${keptLangs(p).map((l) => `<span class="lg">${esc(l)}</span>`).join('')}</span>${pqb}<span class="sp"></span><span class="c">${R.loading ? '…' : `${n || 'no'} result${n === 1 ? '' : 's'}`}</span></div>${pqrow}`;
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
    const st = defSt() || { q: defaultQuery('definitions'), P: {}, pq: {}, pqOpen: {} };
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
  // Destination buttons shared by a whole suggestion's Use, one suggestion
  // example's Use, and a pill's Move-to (SR5/SR3).
  function destButtons(usedKey, { allowNew = true, allowUnsorted = false } = {}) {
    const u = E.sx.used[usedKey];
    const items = [];
    if (allowNew) items.push(`<button class="mi act" data-act="s-new" data-v="${esc(usedKey)}">${ic('plus')} Add as new ${circ(E.f.senses.length + 1)}</button>`);
    if (E.f.senses.length) items.push('<div class="mh">Merge into</div>');
    E.f.senses.forEach((c, i) => {
      items.push(`<button class="mi" data-act="s-merge" data-v="${c._id}" ${u === c._id ? 'disabled' : ''}><span class="nn">${i + 1}</span><span class="tx"><b>${esc(headText(c.definition) || '—')}</b>${u === c._id ? '<small>already here</small>' : ''}</span></button>`);
    });
    if (allowUnsorted) items.push(`<button class="mi" data-act="s-merge" data-v="tray" ${u === 'tray' ? 'disabled' : ''}>${ic('tray')} Unsorted${u === 'tray' ? ' <small>already here</small>' : ''}</button>`);
    return items;
  }
  function sActItems() {
    const A = S.sact;
    if (A) {
      // SR5: one example alone goes to a sense or Unsorted — no "add as new".
      if (A.kind === 'sugex') return destButtons(`sugex:${A.key}`, { allowNew: false, allowUnsorted: true });
      return destButtons(A.id, { allowNew: true, allowUnsorted: false });
    }
    const m = S.spop;
    if (!m) return [];
    if (m.kind === 'card') {
      const c = sCard(m.c); if (!c) return [];
      const i = sIdx(m.c); const langs = defLangs(c.definition).filter((l) => hasL(c.definition, l));
      return [
        `<button class="mi" data-act="s-mv" data-v="-1" ${i === 0 ? 'disabled' : ''}>${ic('upa')} Move up</button>`,
        `<button class="mi" data-act="s-mv" data-v="1" ${i === E.f.senses.length - 1 ? 'disabled' : ''}>${ic('dna')} Move down</button>`,
        ...(langs.length > 1 ? langs.map((l) => `<button class="mi" data-act="s-split" data-l="${l}">${ic('split')} Split ${l.toUpperCase()} out</button>`) : []),
        '<div class="sep"></div>', `<button class="mi danger" data-act="s-cdel">${ic('trash')} Delete ${circ(i + 1)}</button>`];
    }
    if (m.kind === 'ex') {
      const n = exList(m.c).length;
      return [
        `<button class="mi" data-act="s-exmv" data-v="-1" ${m.i === 0 ? 'disabled' : ''}>${ic('upa')} Move up</button>`,
        `<button class="mi" data-act="s-exmv" data-v="1" ${m.i >= n - 1 ? 'disabled' : ''}>${ic('dna')} Move down</button>`,
        '<div class="mh">Move to</div>',
        ...E.f.senses.filter((c) => c._id !== m.c).map((c) => `<button class="mi" data-act="s-exto" data-v="${c._id}"><span class="nn">${sIdx(c._id) + 1}</span><span class="tx"><b>${esc(headText(c.definition) || '—')}</b></span></button>`),
        m.c !== 'tray' ? `<button class="mi" data-act="s-exto" data-v="tray">${ic('tray')} Unsorted</button>` : '',
        `<button class="mi" data-act="s-exto" data-v="new">${ic('plus')} New sense</button>`,
        '<div class="sep"></div>', `<button class="mi danger" data-act="s-exdel" data-c="${m.c}" data-i="${m.i}">${ic('trash')} Delete</button>`];
    }
    // SR3 phone: tap a pill for Edit · Move to ①②…/New sense · Delete.
    if (m.kind === 'pill') {
      const s = sCard(m.c); if (!s) return [];
      return [
        `<button class="mi" data-act="s-pmedit">${ic('pen')} Edit</button>`,
        '<div class="mh">Move to</div>',
        ...E.f.senses.filter((c) => c._id !== m.c).map((c) => `<button class="mi" data-act="s-pmto" data-v="${c._id}"><span class="nn">${sIdx(c._id) + 1}</span><span class="tx"><b>${esc(headText(c.definition) || '—')}</b></span></button>`),
        `<button class="mi" data-act="s-pmto" data-v="new">${ic('plus')} New sense</button>`,
        '<div class="sep"></div>', `<button class="mi danger" data-act="s-pmdel">${ic('trash')} Delete</button>`];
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
    if (S.sact && !S.sact.kind) {
      const x = S.sact.pay;
      if (x) {
        const t = headText(x.def);
        hd = `<div class="sh" style="padding-bottom:2px"><span class="prov">${esc(x.provider)}</span><span class="sp"></span><button class="ib" data-act="s-close2" aria-label="Close">${ic('x')}</button></div><div class="asum"><b>${esc(t)}</b>${x.labels.length || x.complement ? `<small><i>${x.labels.map(esc).join(' · ')}</i>${x.complement ? ` + ${esc(x.complement)}` : ''}</small>` : ''}</div>`;
      }
    } else if (S.sact && S.sact.kind === 'sugex') {
      hd = `<div class="sh" style="padding-bottom:2px"><span class="sp"></span><button class="ib" data-act="s-close2" aria-label="Close">${ic('x')}</button></div>`;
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
      // NA6: with no similar note the sheet still opens (quiet chip) — its
      // last row, Merge with…, reaches any note.
      const chip = (sim.length ? `<button class="chip simbadge" data-act="similar">${ic('merge', 's')} ${sim.length} similar</button>` : (E.id && E.simLoaded ? `<button class="chip" data-act="similar">${ic('merge', 's')} 0 similar</button>` : '')) + relPill();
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
      : (E.id ? '<button class="lnk nosim" data-act="similar" style="color:var(--faint)" title="Open Similar notes — Merge with any note">No similar notes</button>' : '<span style="color:var(--faint)">No similar notes</span>');
    const ban = dupBanner();
    return `<div class="wrap">${belt}${ban}
      <div class="dmeta" style="${ban ? 'padding-top:18px' : ''}"><div class="meta">${metaBits()}</div><div class="simline">${simline}${relPill()}</div></div>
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
      // editor-panel-nav PN6: Save & mark ready takes Delete's old place on
      // the bar; Delete moves into the ⋯ tray (its `D` shortcut and confirm
      // are unchanged — the keyboard map and `t-del` dispatch both still key
      // off the action name, not where a button for it lives).
      return `<div class="bar"><div class="bari">
      <button class="ib" data-act="t-ready-here" aria-label="Save and mark ready">${ic('check')}${d ? 'Save &amp; mark ready' : ''}</button>
      ${d ? `<button class="ib" data-act="t-skip" aria-label="Skip">${ic('skip')}Skip <kbd>S</kbd></button>` : ''}
      <button class="ib" data-act="t-prev" aria-label="Previous">${ic('prev')}${d ? 'Previous <kbd>T</kbd>' : ''}</button>
      ${d ? '<span class="sp"></span>' : ''}
      <button class="ib" data-act="menu" aria-label="More actions">${ic('more')}</button>
      ${prefillBtn()}
      <button class="pri" data-act="t-ready">Ready &amp; next <kbd>R</kbd></button></div></div>`;
    }
    if (ctx === 'note') {
      return `<div class="bar"><div class="bari">
      <button class="ib" data-act="go" data-v="notes" aria-label="Back to notes">${ic('back')}${d ? 'Notes' : ''}</button>
      <div class="stseg" role="group" aria-label="Status"><button data-act="status" data-v="draft" aria-pressed="${E.f.status === 'draft'}"${E.stored && E.stored.status === 'ready' ? ' disabled title="A ready note is never un-marked — replace it instead"' : ''}>Draft</button><button data-act="status" data-v="ready" aria-pressed="${E.f.status === 'ready'}">Ready</button></div>
      ${d ? `<button class="ib" data-act="dup" aria-label="Duplicate note">${ic('dup')}Duplicate</button>` : ''}
      ${d ? '<span class="sp"></span>' : ''}
      <button class="ib" data-act="menu" aria-label="More actions">${ic('more')}</button>
      ${prefillBtn()}
      <button class="pri ${isDirty() ? '' : 'clean'}" data-act="save" id="savebtn">${saveLabel()}</button></div></div>`;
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
    // stabbur-refurbishing-fixes D5/D6: Back to draft lives here, not in the
    // status control — it is a swap through /move, never an un-readying.
    const backItem = E && E.id && E.stored && E.stored.status === 'ready' && !E.stored.deleted_at
      ? '<div class="sep"></div><button data-act="n-back">Back to draft<small>replace it with another draft; this content opens as a new draft</small></button>' : '';
    if (S.menu === 'triage') return `<div class="pop" role="menu">${S.vp === 'phone' ? '<button data-act="t-skip">Skip<span class="sp"></span><kbd>S</kbd></button>' : ''}${forceItem}<button data-act="tdup">Duplicate note</button>${backItem}<button data-act="t-back">Send to back<span class="sp"></span><kbd>E</kbd></button><button data-act="t-save">Save<span class="sp"></span><kbd>M</kbd></button><button class="danger" data-act="t-del">Delete<span class="sp"></span><kbd>D</kbd></button></div>`;
    if (S.menu === 'note') return `<div class="pop" role="menu">${forceItem}<button data-act="n-ready">Save &amp; mark ready</button><button data-act="dup">Duplicate note</button>${backItem}<button class="danger" data-act="n-del">Delete note</button></div>`;
    return '';
  }

  /* ----------------------------------------------------- picker menus -- */
  // note-list-filters NL1: the list-style sections of the one shared filter
  // model (status/type/pos/origin/source language) — presence, the date
  // ranges and search/sort have their own renderers below, since they are
  // not a flat option list.
  const FDEF = {
    status: { l: 'Status', single: 1, o: [['any', 'Any'], ['draft', 'Draft'], ['ready', 'Ready']] },
    type: { l: 'Type', o: TYPES.map((t) => [t, t]) },
    pos: { l: 'Part of speech', o: POS.map((t) => [t, t]) },
    origin: { l: 'Origin', o: ORIGIN_OPTS },
    source_lang: { l: 'Source language', single: 1, o: [['any', 'Any'], ...LANG_OPTS] },
  };

  function langOptions(current) {
    const out = [];
    [...(settings().default_target_langs || []), ...LANG_FALLBACK, current].forEach((l) => { if (l && !out.includes(l)) out.push(l); });
    return out.map((l) => [l, l]);
  }
  function pickDef(k) {
    if (k === 'pos') return { h: 'Part of speech', o: [['', '—'], ...POS.map((t) => [t, t]), ['__c', 'custom…']], get: () => E.f.pos, set: (v) => { if (v === '__c') { E.customPos = true; return; } setPos(v); } };
    // NA6 / D176: a READY note's type change is a move (its content into a
    // new draft of that type, the ready note replaced); a draft switches in
    // place as before.
    if (k === 'type') return { h: 'Type', o: TYPES.map((t) => [t, t]), get: () => E.f.type, set: (v) => { if (v === E.f.type) return; if (E.id && E.stored && E.stored.status === 'ready' && !E.stored.deleted_at) { openRp('move', v); return; } E.f.type = v; } };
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
    // note-list-filters NL4: the phone/desktop quick Sort popover — a
    // single-select list whose re-pick of the active column flips its
    // direction, via the same setSortFor() the headers and sheets use.
    if (k === 'sort') {
      const hasQ = !!(N.F.q || '').trim();
      const isBest = effectiveSort('n') === 'best';
      const curCol = N.sort.replace(/_(asc|desc)$/, '');
      return {
        h: 'Sort by',
        o: [...(hasQ ? [['__best', 'Best match']] : []), ...SORT_COLS],
        get: () => (isBest ? '__best' : curCol),
        set: (v) => { setSortFor('n', v); N.offset = 0; fetchNotes(); },
      };
    }
    // NL7: the Rows-per-page picker, stored server-side (D165).
    if (k === 'rows') {
      return {
        h: 'Rows per page',
        o: [25, 50, 100, 200].map((n) => [String(n), String(n)]),
        get: () => String(notesRowsPerPage()),
        set: (v) => { N.limit = Number(v); N.offset = 0; patchSettings({ notes_rows_per_page: Number(v) }); fetchNotes(); },
      };
    }
    if (k.startsWith('f:')) {
      const f = k.slice(2); const D = FDEF[f];
      if (!D) return null; // 'f:pres' / 'f:created' / 'f:updated' — custom popovers, see menuHtml()
      return {
        h: D.l, o: D.o, multi: !D.single,
        get: () => (D.single ? (N.F[f] || 'any') : multiVals(N.F, f)),
        set: (v) => { if (D.single) setSingle(N.F, f, v); else toggleMulti(N.F, f, v); N.offset = 0; fetchNotes(); },
      };
    }
    return null;
  }
  function menuHtml() {
    if (!S.pick) return '';
    // The desktop Has/missing, Created and Updated filter buttons open a
    // custom popover (a presence grid or a date-range block), not a plain
    // option list — same positioning as every other picker, different body.
    if (['f:pres', 'f:created', 'f:updated'].includes(S.pick.k)) {
      const body = S.pick.k === 'f:pres' ? presGridHtml('n', N.F) : dateBlockHtml('n', N.F, S.pick.k.slice(2));
      return `<div class="menu fpop wide ${S.pick.up ? 'up' : ''}" style="left:${S.pick.x}px;top:${S.pick.y}px">${body}</div>`;
    }
    const D = pickDef(S.pick.k);
    if (!D) return '';
    const val = D.get();
    const on = (v) => (D.multi ? val.includes(v) : val === v);
    return `<div class="menu ${S.pick.up ? 'up' : ''}" role="listbox" style="left:${S.pick.x}px;top:${S.pick.y}px">${D.h ? `<div class="mh">${D.h}</div>` : ''}${D.o.map(([v, l]) => `<button class="mi" role="option" data-act="pickv" data-v="${esc(v)}" aria-checked="${on(v)}"><span class="ck">${on(v) ? ic('check', 's') : ''}</span>${esc(l)}</button>`).join('')}${D.acts ? `<div class="sep"></div>${D.acts.map(([v, l]) => `<button class="mi act" data-act="pickv" data-v="${esc(v)}"><span class="ck"></span>${esc(l)}</button>`).join('')}` : ''}</div>`;
  }
  const scroller = () => mainEl.querySelector('.scroll');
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
  function sheetShell(label, title, inner, foot = '', extra = '', back = '') {
    const a = S.sheet.anim ? 'anim' : '';
    return `<div class="sheetwrap ${a}"><div class="scrim" data-act="close"></div><div class="sheet" role="dialog" aria-label="${esc(label)}">
      <div class="grab"></div><div class="sh">${back ? `<button class="ib" data-act="${back}" aria-label="Back">${ic('back')}</button>` : ''}<h3>${title}</h3><span class="sp"></span><button class="ib" data-act="close" aria-label="Close">${ic('x')}</button></div>${inner}${foot}${extra}</div></div>`;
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
    if (k === 'mwith') return mwithSheet();
    if (k === 'move' || k === 'replace' || k === 'back') return rpSheet();
    if (k === 'dups') return E.dup.length ? dupsSheet() : '';
    if (k === 'definitions') return sensesSheet();
    if (k === 'ipa') return ipaSheet();
    if (k === 'audio') return audioSheet();
    return suggestSheet(k);
  }
  function used(k, c) {
    const f = E.f;
    if (k === 'translations') return f.translations.some((t) => t.text === c.v && t.lang === c.lang);
    if (k === 'pos') return !!c.v && f.pos === c.v;
    if (k === 'ipa') return f.transcription.trim() === c.v;
    if (k === 'inflections') {
      const keys = shapeKeys(f.pos).filter((x) => x in c.v);
      return keys.length > 0 && keys.every((x) => (f.inflections[x] || '') === String(c.v[x]));
    }
    if (k === 'stt') return f.text.trim() === c.v;
    if (k === 'audio') { const A = E.au[audKey(c)]; const sha = c.sha || (A && A.sha); return !!sha && E.usedSha === sha && f.audio_blob === E.usedBlob; }
    return false;
  }
  function candRow(k, p, c, i) {
    if (c.gap) return `<div class="none">No entry for “${esc(c.token)}”</div>`;
    const u = used(k, c);
    const busy = S.sheet.busy === `${p}:${i}`;
    const confirmStt = k === 'stt' && S.sheet.confirmStt === `${p}:${i}`;
    let label = u ? 'Used' : 'Use';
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
      return `<div class="cd inf"><div class="v"><table class="mt">${entries.map(([a, b]) => `<tr><th title="${esc(shapeLabel(a))}">${esc(shapeLabel(a))}</th><td>${esc(b)}</td></tr>`).join('')}</table>${c.ctx ? `<small>${esc(c.ctx)}</small>` : ''}</div>${btn}</div>`;
    }
    const v = `<b>${esc(c.v || c.raw || '')}</b>`;
    const lead = k === 'translations' ? `<span class="lg">${esc(c.lang)}</span>` : '';
    return `<div class="cd">${lead}<div class="v">${v}${c.ctx ? `<small>${esc(c.ctx)}</small>` : ''}</div>${btn}</div>`;
  }
  function orderedList(k, list) {
    // One box per provider covers several languages now, so rows are
    // grouped by language in the operator's own target-language order —
    // the box reads top to bottom the way the Translations field does.
    // Within a language smia's order stands (task 4.6).
    if (k === 'translations') {
      const langs = targetLangs();
      const grouped = langs.flatMap((l) => list.filter((c) => c.lang === l));
      const rest = list.filter((c) => !langs.includes(c.lang));
      return grouped.concat(rest);
    }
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
    const { off } = kindProviders(k);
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

  /* ------------------------------------- IPA and Audio sheets (Item D) -- */
  // stabbur-senses-model Item D, implemented 1-1 from mockups/
  // stabbur-sound.html v2. Both sheets dock on desktop like Senses; both
  // group by DIALECT with collapsible sub-headers (`.dh`), providers in
  // their configured order inside each dialect.
  const PMARK = { ordbokene: 'ob', lexin: 'lx', kaikki: 'kk', dictcc_api: 'dc', dictcc_static: 'ds', google: 'gg' };
  // A candidate's PoS badges (`pos` list): highlighted when it is the
  // note's own part of speech, muted otherwise, absent when there is none.
  const pmb = (c) => (c.pos || []).map((x) => `<span class="pm ${x === E.f.pos ? '' : 'off'}">${esc(POSAB[x] || x)}</span>`).join('');
  function dhBtn(kind, d, n) {
    const k = `${kind}:${d}`; const o = !(S.sheet.dh && S.sheet.dh[k] === false);
    return `<button class="dh" data-act="dh" data-v="${esc(k)}" aria-expanded="${o}">${ic('caret')}${esc(d)}<span class="c">${n}</span></button>`;
  }
  const dhOpen = (kind, d) => !(S.sheet.dh && S.sheet.dh[`${kind}:${d}`] === false);
  // editor-panel-nav PN3: inside a dialect, rows sort biggest place first —
  // Oslo, Fredrikstad, Elverum · Trondheim, Malm · Tromsø, Sandnessjøen — an
  // unranked or empty place follows, in smia's order (a stable sort leaves
  // those exactly where the provider-major build below already put them).
  const PLACE_RANK = ['Oslo', 'Fredrikstad', 'Elverum', 'Trondheim', 'Malm', 'Tromsø', 'Sandnessjøen'];
  const placeRank = (place) => { const i = PLACE_RANK.indexOf(place); return i < 0 ? PLACE_RANK.length : i; };
  // Rows per enabled dialect, in the section's dialect order; inside a
  // dialect the enabled providers in their order (SM26/SM27), then PN3's
  // place rank. `i` is the row's index in its provider's own answer, which
  // the Use button carries.
  function dialectGroups(kind, section, st) {
    const provs = enabledFor(kind);
    return enabledDialects(section).map((d) => ({
      d, rows: provs.flatMap((p) => (((st.P[p] && st.P[p].list) || []).map((c, i) => ({ c, p, i })).filter((x) => x.c.dialect === d)))
        .sort((a, b) => placeRank(a.c.place) - placeRank(b.c.place)),
    })).filter((g) => g.rows.length);
  }
  function soundShell(kind, title, st, body) {
    const spinning = S.sheet.spin && enabledFor(kind).some((p) => st.P[p] && st.P[p].loading);
    const errs = enabledFor(kind).filter((p) => st.P[p] && st.P[p].error).map((p) => `<div class="err">${esc(p)}: ${esc(st.P[p].error)}</div>`).join('');
    return `<div class="sheetwrap ${S.vp === 'desktop' ? 'dock' : ''} ${S.sheet.anim ? 'anim' : ''}"><div class="scrim" data-act="close"></div><div class="sheet" role="dialog" aria-label="${title} suggestions">
    <div class="grab"></div><div class="sh"><h3>${title}</h3><span class="sp"></span><button class="ib" data-act="close" aria-label="Close">${ic('x')}</button></div>
    <div class="shq"><input class="in" id="shq" data-f="q" value="${esc(st.q)}" aria-label="Shared query" spellcheck="false"><button class="ib ${spinning ? 'spin' : ''}" data-act="rerun" aria-label="Ask again">${ic('rerun')}</button></div>
    <div class="shb">${body}${errs}<div class="shf">Order follows Settings · <button data-act="go-set" data-v="${kind === 'ipa' ? 'ipa' : 'audio'}">${title}</button></div></div></div></div>`;
  }
  const kindLoading = (kind, st) => enabledFor(kind).some((p) => !st.P[p] || st.P[p].loading);

  // SM26: the IPA sheet.
  function ipaRow({ c, p, i }) {
    const u = E.f.transcription.trim() === c.v;
    const v = c.partial ? esc(c.v).replace(/…/g, '<span class="el">…</span>') : esc(c.v);
    return `<div class="cd ${c.partial ? 'part' : ''}"><div class="v"><b class="ipa">${v}</b>${pmb(c)}<small>${c.place ? `${esc(c.place)} · ` : ''}<span class="pv">${esc(p)}</span></small></div>
    <button class="use ${u ? 'done' : ''}" data-act="use" data-p="${esc(p)}" data-i="${i}">${u ? 'Used' : 'Use'}</button></div>`;
  }
  function ipaSheet() {
    const st = E.cands.ipa || { q: defaultQuery('ipa'), P: {} };
    const gs = dialectGroups('ipa', 'ipa', st);
    const loading = kindLoading('ipa', st);
    let body;
    if (!enabledFor('ipa').length) body = '<div class="none" style="margin-top:14px">No IPA provider is switched on — Settings → IPA.</div>';
    else if (gs.length) body = `<div class="prv">${gs.map((g) => dhBtn('ipa', g.d, g.rows.length) + (dhOpen('ipa', g.d) ? g.rows.map(ipaRow).join('') : '')).join('')}${loading ? '<div class="skel"></div>' : ''}</div>`;
    else body = `<div class="prv">${loading ? '<div class="skel"></div>' : `<div class="none" style="border:0">No entry for “${esc(st.q)}”</div>`}</div>`;
    return soundShell('ipa', 'IPA', st, body);
  }
  // SM29: Prefill's IPA — the dialect list, then providers, the first
  // candidate that is not partial. Never by render order.
  function ipaPick(st) {
    for (const g of dialectGroups('ipa', 'ipa', st)) for (const r of g.rows) if (!r.c.partial) return r;
    return null;
  }

  // SM27/SM28: the Audio sheet. A row's audio is fetched only on demand
  // (▶ or Use); the Prefill pick's is fetched when the sheet loads. A
  // superset first asks `/tts` for its own transcript, then fetches bytes.
  // `E.au[key]` = { st: 'ld' | 'ok' | 'err', sha, url (object URL), dur }.
  // notes-additional-features NA4: a superset row is identified by provider
  // + transcript + SPEAKER — `voice` where the provider names one (dict.cc),
  // otherwise dialect + place (pygmalion) — so two speakers of one phrase
  // never share a cache entry, and resolve only to their own recording.
  const audSpeaker = (c) => (c.voice ? `v:${c.voice}` : `d:${c.dialect || UNASSIGNED}|${c.place || ''}`);
  const audKey = (c) => (c.sha ? `sha:${c.sha}` : `sup:${c.provider}:${c.v}:${audSpeaker(c)}:${c.occ || 0}`);
  const sameTranscript = (a, b) => String(a || '').trim().toLowerCase() === String(b || '').trim().toLowerCase();
  // A raw /tts candidate (smia's shape) against a superset row: the same
  // transcript (compared as before) AND the same speaker. No fallback.
  const supMatch = (x, c) => sameTranscript(x.transcript, c.v)
    && audSpeaker({ voice: x.voice || '', dialect: x.dialect || UNASSIGNED, place: x.place || '' }) === audSpeaker(c);
  function audLoad(c) {
    const k = audKey(c);
    const A = E.au[k];
    if (A && (A.st === 'ok' || A.st === 'ld')) return A.p;
    const e0 = E;
    const rec = E.au[k] = { st: 'ld' };
    scheduleRender();
    rec.p = (async () => {
      let sha = c.sha;
      if (!sha) {
        const r = await enrich('tts', c.provider, { query: c.v, lang: smiaLang(E.f.source_lang) }, false);
        const cs = (r.status === 200 && r.body && Array.isArray(r.body.candidates)) ? r.body.candidates.filter((x) => x.sha256) : [];
        const hit = cs.filter((x) => supMatch(x, c))[c.occ || 0];
        if (!hit) throw new Error('no recording');
        sha = hit.sha256;
      }
      const resp = await fetch(previewUrl(sha), { cache: 'no-store' });
      if (!resp.ok) throw new Error(`audio ${resp.status}`);
      const url = URL.createObjectURL(await resp.blob());
      const dur = await metaDuration(url);
      Object.assign(rec, { st: 'ok', sha, url, dur });
      return rec;
    })().catch(() => {
      rec.st = 'err';
      if (E === e0) toast('Could not load that recording');
      return null;
    }).finally(() => { if (E === e0) scheduleRender(); });
    return rec.p;
  }
  async function audPlay(c) {
    const k = audKey(c);
    if (S.playKey === k) { stopAudio(); render(); return; }
    const A0 = E.au[k];
    if (A0 && A0.st === 'ld') return;
    const e0 = E;
    const A = await audLoad(c);
    if (!A || E !== e0) return;
    stopAudio();
    PREVIEW.src = A.url;
    S.playKey = k;
    PREVIEW.play().catch(() => { S.playKey = null; toast('Could not play that recording'); render(); });
    render();
  }
  // SM29: Prefill's audio — the audio dialect list (Unassigned at its
  // configured place), then providers, the first EXACT recording.
  // Supersets are never picked.
  function audioPick(st) {
    for (const g of dialectGroups('audio', 'audio', st)) for (const r of g.rows) if (r.c.sha && !r.c.sup) return r;
    return null;
  }
  async function audioSheetLoaded() {
    const e0 = E; const st = E.cands.audio;
    if (!st) return;
    await Promise.all(enabledFor('audio').map((p) => st.W && st.W[p]));
    if (E !== e0 || !S.sheet || S.sheet.kind !== 'audio' || E.cands.audio !== st) return;
    const pk = audioPick(st);
    if (pk) audLoad(pk.c);
  }
  const hostOf = (url) => { try { return new URL(url).host.replace(/^www\./, ''); } catch { return ''; } };
  function linkUrl(st, p, q) {
    const hit = st.L && (st.L.links || []).find((l) => l.provider === p);
    return hit ? hit.url : null;
  }
  // The query in normal ink inside a superset's longer, greyed phrase.
  function hlq(t, q) {
    const qs2 = [q, String(q).split(/\s+/).pop()].filter(Boolean);
    for (const x of qs2) {
      const i = t.toLowerCase().indexOf(x.toLowerCase());
      if (i >= 0) return `${esc(t.slice(0, i))}<mark>${esc(t.slice(i, i + x.length))}</mark>${esc(t.slice(i + x.length))}`;
    }
    return esc(t);
  }
  function audRow(r, prev, take, q) {
    const { c, p, i } = r;
    const k = audKey(c); const A = E.au[k]; const st = A ? A.st : null;
    const loaded = st === 'ok'; const on = S.playKey === k;
    const u = used('audio', c); const busy = S.sheet.busy === k;
    const rep = !!prev && prev.c.v === c.v && !c.sup && !prev.c.sup;
    const who = c.place ? (take > 1 ? `${c.place} · ${take}` : c.place) : c.voice || p;
    const meta = [c.senses.length ? `<span class="sn2">${c.senses.map(esc).join(' ')}</span>` : '', esc(who), loaded && A.dur ? `<span class="du">${A.dur.toFixed(2)} s</span>` : ''].filter(Boolean).join(' · ');
    const cls = st === 'ld' ? 'ld' : on ? 'on' : loaded ? '' : 'cold';
    const badges = pmb(c);
    return `<div class="cd au ${c.sup ? 'sup' : ''} ${rep ? 'rep' : ''}"><button class="pl ${cls}" data-act="aplay" data-p="${esc(p)}" data-i="${i}" aria-label="Play">${ic(on ? 'pause' : 'play')}</button>
    <div class="v">${rep ? '' : `<b>${c.sup ? hlq(c.v, q) : esc(c.v)}</b>${badges}`}<small>${rep ? badges.replace(/class="pm/g, 'style="margin:0 6px 0 0" class="pm') : ''}${meta}</small></div>
    <button class="use ${u ? 'done' : ''}" data-act="use" data-p="${esc(p)}" data-i="${i}" ${busy ? 'disabled' : ''}>${busy ? '…' : u ? 'Used' : 'Use'}</button></div>`;
  }
  function audioSheet() {
    const st = E.cands.audio || { q: defaultQuery('audio'), P: {} };
    const q = st.q.trim();
    let body = '';
    // 1. Links, when any link provider is on (one /links answer).
    const ls = kindProviders('audio').links;
    if (ls.length) {
      body += `<div class="prv">${ls.map((l) => {
        const url = linkUrl(st, l, q);
        if (!url) return `<div class="cd lk"><div class="v"><b>${esc(l)}</b><small>${st.L && st.L.loading ? '…' : '—'}</small></div></div>`;
        return `<a class="cd lk" href="${esc(url)}" target="_blank" rel="noopener noreferrer"><div class="v"><b>${esc(l)}</b><small>${esc(hostOf(url))}</small></div><span class="ex">${ic('ext')}</span></a>`;
      }).join('')}</div>`;
    }
    // 2. Unassigned speakers, 3. dialects in the audio dialect order.
    const gs0 = dialectGroups('audio', 'audio', st);
    const gs = [...gs0.filter((g) => g.d === UNASSIGNED), ...gs0.filter((g) => g.d !== UNASSIGNED)];
    const loading = kindLoading('audio', st);
    if (!enabledFor('audio').length) body += '<div class="none" style="margin-top:14px">No audio provider is switched on — Settings → Audio.</div>';
    else if (gs.length) {
      body += `<div class="prv">${gs.map((g) => {
        const seen = {};
        return dhBtn('tts', g.d, g.rows.length) + (dhOpen('tts', g.d) ? g.rows.map((r, j) => {
          const tk = `${r.c.place}|${r.c.v}`; seen[tk] = (seen[tk] || 0) + 1;
          return audRow(r, g.rows[j - 1], r.c.place ? seen[tk] : 0, q);
        }).join('') : '');
      }).join('')}${loading ? '<div class="skel"></div>' : ''}</div>`;
    } else body += `<div class="prv">${loading ? '<div class="skel"></div>' : `<div class="none" style="border:0">No recording for “${esc(q)}”</div>`}</div>`;
    // stabbur-triage-queues D9's reuse search stays, below the recordings.
    body += reuseBox();
    return soundShell('audio', 'Audio', st, body);
  }

  /* ------------------------------------- Related expressions (Item F) -- */
  // stabbur-senses-model Item F, implemented 1-1 from mockups/
  // stabbur-expressions.html v2. A Related pill in the note header opens a
  // drawer (side on desktop, bottom sheet on phone) of smia's
  // `/expressions` candidates; + opens a create popup filled ONLY from the
  // candidate. Nothing is stored on the note (SM35).
  //
  // The drawer, the popup and their menus live in `xLayer`, outside the
  // part of #app that `render()` rebuilds: every popup edit patches the DOM
  // in place, so a render triggered by anything else (a lookup landing, a
  // waveform decoding) never resets, flashes or scrolls it (SM37, SM-F08).
  const POS_TYPES = ['word', 'expression'];
  // The identical-note rule (similarity.identity_key, stabbur-duplicates
  // D1), mirrored here because the popup's identical banner follows the
  // edited text with no request (SM39, SM-F08): lowercase, punctuation
  // out, whitespace collapsed, a leading `å` and article and a trailing
  // `seg` dropped.
  function identityKey(v) {
    if (typeof v !== 'string') return '';
    const s0 = v.toLowerCase().replace(/[^\p{L}\p{N}\s]|_/gu, '').replace(/\s+/g, ' ').trim();
    return s0.replace(/^å\s+/, '').replace(/^(en|et|ei|den|det)\s+/, '').replace(/\s+seg$/, '').trim();
  }
  const X = { open: false, anim: false, group: null, pop: null, menu: null, undo: null, fresh: null, ids: null, idsP: null, xdr: null };
  let xSeq = 0;
  const xL = (id) => document.getElementById(id);
  // Every live word/expression note's identity key, asked when the drawer
  // opens (and by a Prefill's count): a row matching one shows ✓ (SM35).
  function loadIdKeys(force) {
    if (X.idsP && !force) return X.idsP;
    X.idsP = api('/api/notes/identity_keys').then((r) => {
      const m = new Map();
      if (r.status === 200 && Array.isArray(r.body)) r.body.forEach((n) => { if (n.key && !m.has(n.key)) m.set(n.key, n); });
      X.ids = m;
      xDataChanged(); scheduleRender();
      return m;
    });
    return X.idsP;
  }
  const noteFor = (k) => (X.ids && X.ids.get(k)) || null;
  // SM36: one group per identity across the enabled providers, in
  // provider order — identical expressions are ONE row/popup.
  function xGroups() {
    const st = E && E.cands.expressions; const m = new Map();
    if (!st) return [];
    enabledFor('expressions').forEach((p) => ((st.P[p] && st.P[p].list) || []).forEach((c) => {
      const k = identityKey(c.text);
      if (!k) return;
      if (!m.has(k)) m.set(k, { k, cands: [] });
      m.get(k).cands.push(c);
    }));
    return [...m.values()];
  }
  const xFirst = (c) => { const d = c && c.senses && c.senses[0]; return d ? headText(d.def) : ''; };
  // senses-editor-rehaul SR10: two candidates are the "same" expression when
  // ANY comparison-form variant of one matches ANY of the other's. A
  // comparison form: lower-case, drop a leading "å" and final punctuation,
  // drop pronoun/object slot words wherever they appear as whole words, and
  // — for each parenthesised group — either remove it entirely (with its
  // leading space) or unwrap it (keep the content, drop the parens).
  const SR10_SLOTS = new Set(['man', 'en', 'noen', 'noe', 'ens', 'meg', 'deg', 'seg', 'sin']);
  const dropSlotWords = (s) => s.split(/\s+/).filter((w) => w && !SR10_SLOTS.has(w)).join(' ');
  function expressionCompareForms(text) {
    let s = String(text || '').toLowerCase().trim();
    s = s.replace(/^å\s+/, '').replace(/[.!?,:;]+$/g, '').trim();
    const groups = [...s.matchAll(/\([^)]*\)/g)].map((m) => m[0]);
    let removed = s; let unwrapped = s;
    groups.forEach((g) => {
      removed = removed.replace(new RegExp(`\\s?${g.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`), '');
      unwrapped = unwrapped.replace(g, g.slice(1, -1));
    });
    const norm = (str) => dropSlotWords(str.replace(/\s+/g, ' ').trim());
    return new Set([norm(removed), norm(unwrapped)]);
  }
  // A single deterministic form, for the Expression-grouping sort only.
  const primaryCompareForm = (text) => [...expressionCompareForms(text)][0] || '';
  // One union-find pass over every enabled provider's candidates (SR10): a
  // merged row's displayed text is the first provider's, in provider order
  // (SM36's rule, extended from exact-identity to variant matches).
  function xVariantGroups() {
    const st = E && E.cands.expressions;
    if (!st) return [];
    const all = [];
    enabledFor('expressions').forEach((p) => ((st.P[p] && st.P[p].list) || []).forEach((c) => all.push(c)));
    const n = all.length; const parent = all.map((_, i) => i);
    const find = (i) => { while (parent[i] !== i) { parent[i] = parent[parent[i]]; i = parent[i]; } return i; };
    const forms = all.map((c) => expressionCompareForms(c.text));
    for (let i = 0; i < n; i += 1) {
      for (let j = i + 1; j < n; j += 1) {
        let hit = false;
        for (const v of forms[i]) { if (forms[j].has(v)) { hit = true; break; } }
        if (hit) { const ra = find(i); const rb = find(j); if (ra !== rb) parent[ra] = rb; }
      }
    }
    const porder = enabledFor('expressions');
    const groups = new Map();
    all.forEach((c, i) => { const r = find(i); if (!groups.has(r)) groups.set(r, { k: `vg${r}`, cands: [] }); groups.get(r).cands.push(c); });
    groups.forEach((g) => g.cands.sort((a, b) => porder.indexOf(a.provider) - porder.indexOf(b.provider)));
    return [...groups.values()];
  }
  // The pill's number: expressions that are not notes yet, once known.
  function relCount() {
    const st = E && E.cands.expressions;
    if (!st || !st.fetched || !X.ids || kindLoading('expressions', st)) return null;
    return xGroups().filter((g) => !noteFor(g.k)).length;
  }
  function relPill() {
    if (!E || !POS_TYPES.includes(E.f.type)) return '';
    const n = relCount();
    return `<button class="chip" data-act="x-drawer">Related${n != null ? ` <b class="xc">${n}</b>` : ''}</button>`;
  }
  function xSense(x, provider) {
    return {
      id: `xs${++xSeq}`, def: { ...x.def }, complement: x.complement || '', labels: (x.labels || []).slice(), provider,
      examples: (x.examples || []).map((e) => ({ ...e, id: `xe${++xSeq}` })),
    };
  }
  // The union a popup opens with (SM36): senses concatenated in provider
  // order, never merged into each other; the first PoS; audio if any has it.
  // `k` is either an identityKey (SM36, Provider rows and the create popup's
  // own merges) or a variant-group key `vg<n>` from `xVariantGroups` (SR10,
  // Expression rows only).
  function xUnion(k) {
    const g = typeof k === 'string' && k.startsWith('vg')
      ? xVariantGroups().find((x) => x.k === k)
      : xGroups().find((x) => x.k === k);
    if (!g) return null;
    const cs = g.cands; const ac = cs.find((c) => c.audio);
    return {
      k, text: cs[0].text, pos: (cs.find((c) => c.pos) || {}).pos || '',
      audio: !!ac, audioText: ac ? ac.text : '', audioProv: ac ? ac.provider : '',
      senses: cs.flatMap((c) => c.senses.map((x) => xSense(x, c.provider))),
    };
  }

  /* the drawer: senses-editor-rehaul SR6/SR10/SR11 — each row shows its
     candidate's sense lines AND each line's examples, both pullable into a
     sense or Unsorted (desktop: drag or Use; phone: Use → action sheet). */
  const relUsedLbl = (k) => { const v = E.sx.used[k]; if (!v) return ''; return v === 'tray' ? ic('tray') : circ(sIdx(v) + 1); };
  function xLineText(def) {
    return defLangs(def).filter((l) => hasL(def, l)).map((l) => `${l !== 'nb' ? `<i>${esc(l)}</i>` : ''}${esc(def[l].join(', '))}`).join(' &nbsp;');
  }
  function xSenseLineRows(rowKey, u) {
    const d = S.vp === 'desktop'; const multi = u.senses.length > 1;
    return u.senses.map((s, si) => {
      const lk = `rl:${rowKey}:${si}`; const lu = E.sx.used[lk];
      const exs = (s.examples || []).map((e, ei) => {
        const ek = `rex:${rowKey}:${si}:${ei}`; const eu = E.sx.used[ek];
        return `<div class="xe ${eu ? 'used' : ''}" ${d ? `draggable="true" data-dg="${ek}"` : ''}><span>${esc(e.nb)}</span><button class="use mini ${eu ? 'done' : ''}" data-act="x-pull" data-v="${ek}">${eu ? `Used ${relUsedLbl(ek)}` : 'Use'}</button></div>`;
      }).join('');
      const bd = E.sx.bind[xBindKey(u.text, s)];
      const bmark = bd && sCard(bd) ? `<span class="bnd" title="pulls from this sense go to ${circ(sIdx(bd) + 1)}">→ ${circ(sIdx(bd) + 1)}</span>` : '';
      return `<div class="xs ${lu ? 'used' : ''}" ${d ? `draggable="true" data-dg="${lk}"` : ''}>${multi ? `<span class="xn">${si + 1}</span>` : ''}<span class="xv">${xLineText(s.def)}${s.complement ? ` <span class="c">+ ${esc(s.complement)}</span>` : ''}${bmark}</span><button class="use mini ${lu ? 'done' : ''}" data-act="x-pull" data-v="${lk}">${lu ? `Used ${relUsedLbl(lk)}` : 'Use'}</button></div>${exs}`;
    }).join('');
  }
  function xRow(k, label, pos, marks) {
    const n = noteFor(identityKey(label)); const p = X.pop; const inpop = !!(p && p.keys.includes(k)); const canM = !!(p && S.vp === 'desktop' && !inpop);
    const btn = n
      ? `<button class="xa ok ${X.fresh === identityKey(label) ? 'new' : ''}" data-act="x-open" data-v="${esc(n.id)}" aria-label="Open ${esc(n.text)}" title="Open note">${ic('check')}</button>`
      : `<button class="xa" data-act="x-create" data-v="${esc(k)}" aria-label="Create note: ${esc(label)}" title="Create note">${ic('plus')}</button>`;
    const mb = canM ? `<button class="xa xm" data-act="x-merge" data-v="${esc(k)}" aria-label="Merge into popup" title="Merge into popup">${ic('into')}</button>` : '';
    const mk = marks ? `<span class="lgs">${marks.map((m) => `<span class="lg" title="${esc(m)}">${esc(PMARK[m] || m)}</span>`).join('')}</span>` : '';
    const u = xUnion(k);
    return `<div class="xr2"><div class="xh"><b>${esc(label)}</b>${pos ? `<span class="pm">${esc(POSAB[pos] || pos)}</span>` : ''}${mk}${mb}${btn}</div>${u ? xSenseLineRows(k, u) : ''}</div>`;
  }
  const xSkel = () => `<div class="skw">${'<div class="skel"></div>'.repeat(6)}</div>`;
  // SR11: a per-provider query override, kept on the same `pq`/`pqOpen`
  // state the IPA/audio sheets already use (E.cands.expressions), so it
  // survives a grouping switch exactly as theirs survives a sheet reopen.
  function xProvHeadExtra(p) {
    const st = E.cands.expressions; if (!st) return '';
    const q = st.q || '';
    const over = st.pq[p] !== undefined && st.pq[p].trim() && st.pq[p].trim() !== q.trim();
    return `<button class="pqb ${over ? 'over' : ''}" data-act="x-pqedit" data-p="${esc(p)}" title="Query for ${esc(p)} only">${over ? `“${esc(st.pq[p].trim())}”` : `${ic('pen', 's')} query`}</button>`;
  }
  function xProvPqRow(p) {
    const st = E.cands.expressions; if (!st || !st.pqOpen[p]) return '';
    return `<div class="pqrow"><input class="in" data-f="xpq" data-p="${esc(p)}" value="${esc(st.pq[p] !== undefined ? st.pq[p] : '')}" aria-label="Query for ${esc(p)}" spellcheck="false" placeholder="${esc(st.q)}"><button class="ib" data-act="x-pqreset" data-p="${esc(p)}" title="Back to the shared query">Reset</button><button class="ib" data-act="x-prerun" data-p="${esc(p)}" aria-label="Run ${esc(p)} again">${ic('rerun')}</button></div>`;
  }
  function xListHtml() {
    if (!E) return '';
    const provs = enabledFor('expressions');
    if (!provs.length) return '<div class="none">No expressions provider is switched on — Settings → Expressions.</div>';
    const st = E.cands.expressions;
    if (!st || !X.ids) return xSkel();
    const loading = kindLoading('expressions', st);
    const errs = provs.filter((p) => st.P[p] && st.P[p].error).map((p) => `<div class="err">${esc(p)}: ${esc(st.P[p].error)}</div>`).join('');
    let out;
    if (X.group === 'expression') {
      const hwWords = new Set((E.f.headword || E.f.text || '').toLowerCase().split(/\s+/).filter(Boolean));
      const sortKey = (t) => primaryCompareForm(t).split(/\s+/).filter((w) => w && !hwWords.has(w)).join(' ');
      const groups = xVariantGroups().sort((a, b) => sortKey(a.cands[0].text).localeCompare(sortKey(b.cands[0].text)));
      out = groups.map((g) => {
        const pc = g.cands.find((c) => c.pos);
        return xRow(g.k, g.cands[0].text, pc && pc.pos, [...new Set(g.cands.map((c) => c.provider))]);
      }).join('') + (loading ? '<div class="skel"></div>' : '');
    } else {
      out = provs.map((p) => {
        const R = st.P[p];
        const head = `<div class="xg">${esc(p)}${xProvHeadExtra(p)}<span class="c">${R && !R.loading ? (R.list || []).length : '…'}</span></div>${xProvPqRow(p)}`;
        if (!R || R.loading) return `${head}<div class="skel"></div>`;
        const cs = R.list || [];
        if (!cs.length) return '';
        return head + cs.map((c) => xRow(identityKey(c.text), c.text, c.pos, null)).join('');
      }).join('');
    }
    if (!out && !loading) out = `<div class="none">No expressions for “${esc(st.q)}”</div>`;
    return out + errs;
  }
  const xGroupSeg = (act, v) => `<div class="seg" role="group" aria-label="Group by">${[['provider', 'Provider'], ['expression', 'Expression']].map(([k, l]) => `<button data-act="${act}" data-v="${k}" aria-pressed="${v === k}">${l}</button>`).join('')}</div>`;
  function xSheetHtml() {
    const st = E.cands.expressions || { q: defaultQuery('expressions') };
    const loading = kindLoading('expressions', st);
    return `<div class="sheetwrap ${X.anim ? 'anim' : ''}"><div class="scrim" data-act="x-close"></div><div class="sheet" role="dialog" aria-label="Related">
    <div class="grab"></div><div class="sh"><h3>Related</h3><span class="sp"></span><span id="xgrp">${xGroupSeg('x-grp', X.group)}</span><button class="ib" data-act="x-close" aria-label="Close">${ic('x')}</button></div>
    <div class="shq"><input class="in" id="xshq" data-f="xq" value="${esc(st.q)}" aria-label="Shared query" spellcheck="false"><button class="ib ${loading ? 'spin' : ''}" data-act="x-rerun" aria-label="Run all providers again">${ic('rerun')}</button></div>
    <div class="shb" id="xlist">${xListHtml()}</div></div></div>`;
  }

  /* the create popup */
  const XLANGS = SENSE_LANGS;
  function xExHtml(s, x) {
    return `<div class="ex2" data-e="${x.id}"><span class="eg"></span><div class="et"><span contenteditable="plaintext-only" spellcheck="false" data-ed="xex:${s.id}:${x.id}">${esc(x.nb)}</span>${XLANGS.filter((l) => l !== 'nb' && x[l]).map((l) => `<small>${esc(x[l])}</small>`).join('')}</div><button class="x" data-act="x-exdel" data-c="${s.id}" data-e="${x.id}" aria-label="Remove example">${ic('x')}</button></div>`;
  }
  // A popup sense is always open (SM37): every language line, every
  // example, the complement token; labels faint, never copied.
  function xSenseRow(s, i) {
    const [hl, hp] = senseHead(s.def); const ht = (hp || []).join(', ');
    const others = defLangs(s.def).filter((l) => l !== hl && s.def[l] != null);
    const cpx = `<span class="cpx" contenteditable="plaintext-only" spellcheck="false" data-ed="xcpl:${s.id}" data-ph="+ complement" title="Complement">${esc(s.complement)}</span>`;
    const lbt = s.labels.length ? `<span class="lbt">${esc(s.labels.join(' · '))}</span>` : '';
    const meta = `<span class="smt">${defLangs(s.def).filter((l) => l !== hl && hasL(s.def, l)).join(' ')}${s.examples.length ? `<b class="exn">+${s.examples.length}</b>` : ''}</span>`;
    const lines = others.map((l) => `<div class="tl"><span class="lang">${l}</span><span class="v" contenteditable="plaintext-only" spellcheck="false" data-ed="xdef:${s.id}:${l}">${esc((s.def[l] || []).join(', '))}</span><button class="x" data-act="x-ldel" data-c="${s.id}" data-l="${l}" aria-label="Remove ${l}">${ic('x')}</button></div>`).join('');
    const miss = XLANGS.filter((l) => s.def[l] == null);
    const body = `<div class="snb">${lines}${miss.length ? `<div class="addl">${miss.map((l) => `<button data-act="x-addlang" data-c="${s.id}" data-l="${l}">+ ${l}</button>`).join('')}</div>` : ''}
      <div class="exl">${s.examples.map((x) => xExHtml(s, x)).join('')}</div>
      <button class="add" data-act="x-exadd" data-c="${s.id}">+ Example</button></div>`;
    return `<div class="sn open" data-s="${s.id}"><div class="snh"><span class="nn">${i + 1}</span>
    <div class="snt">${hl !== 'nb' ? `<span class="hl2">${hl}</span>` : ''}<span class="d" contenteditable="plaintext-only" spellcheck="false" data-ed="xdef:${s.id}:${hl}">${esc(ht)}</span>${cpx}${lbt}</div>
    ${meta}<button class="snk sx" data-act="x-sdel" data-c="${s.id}" aria-label="Remove sense">${ic('x')}</button></div>${body}</div>`;
  }
  function xDupHtml() {
    const n = noteFor(identityKey(X.pop.text));
    return n ? `<div class="dupwrap"><button class="dupban" data-act="x-open" data-v="${esc(n.id)}"><span class="ico">${ic('dup')}</span><span class="t"><span class="lbl">Identical</span><span class="nm">${esc(n.text)}</span></span><span class="cta"><span>Open</span></span></button></div>` : '';
  }
  function xWave(peaks) {
    const n = 64; const W = 640; const H = 34; let bars = '';
    for (let i = 0; i < n; i += 1) {
      const p0 = peaks ? peaks[i] || 0 : 0.12; const h = Math.max(3, (0.06 + 0.94 * p0) * (H - 8));
      bars += `<rect x="${(i * (W / n) + 2).toFixed(1)}" y="${((H - h) / 2).toFixed(1)}" width="5" height="${h.toFixed(1)}" rx="2" fill="var(--wave)"/>`;
    }
    return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${bars}</svg>`;
  }
  function xPopHtml(anim) {
    const p = X.pop;
    return `<div class="xdw ${anim ? 'anim' : ''} ${S.vp === 'desktop' && X.open ? 'side' : ''}"><div class="scrim" data-act="x-pclose"></div><div class="xd" role="dialog" aria-modal="true" aria-label="New note">
    <div class="xdh"><button class="tpill" id="x_type" data-act="x-pmenu" data-v="type">${esc(p.type)} ${ic('caret')}</button><span class="sp"></span><button class="ib" data-act="x-pclose" aria-label="Close">${ic('x')}</button></div>
    <div class="xdb">
      <div class="hwrow"><textarea class="hw xt" id="x_text" rows="1" spellcheck="false" aria-label="Norwegian text">${esc(p.text)}</textarea></div>
      <div id="xdup">${xDupHtml()}</div>
      <div class="f" id="x_posf" ${POS_TYPES.includes(p.type) ? '' : 'hidden'}><div class="fl"><label>Part of speech</label></div><button class="selbtn ${p.pos ? '' : 'none'}" id="x_pos" data-act="x-pmenu" data-v="pos"><span>${esc(p.pos || 'part of speech')}</span>${ic('caret')}</button></div>
      <div class="f"><div class="fl"><label>Senses</label></div><div class="sns" id="x_sns">${p.senses.map((x, i) => xSenseRow(x, i)).join('')}</div>
        <div class="xadd"><button class="add" data-act="x-paddsense">+ Add sense</button><button class="add xfrom" data-act="x-pmenu" data-v="from">+ from…</button></div></div>
      <div class="f" id="x_audf" ${p.audio ? '' : 'hidden'}><div class="fl"><label>Audio</label></div><div class="aud ${p.noAudio ? 'off' : ''}" id="x_aud"><button class="pl" data-act="x-play" aria-label="Play">${ic('play')}</button><div class="wv" id="x_wv">${xWave(p.aud && p.aud.peaks)}</div><button class="ch" data-act="x-noaud" aria-pressed="${p.noAudio}">No audio</button></div></div>
    </div>
    <div class="xdf"><button class="sec" data-act="x-pclose">Cancel</button><button class="pri" id="x_create" data-act="x-go" ${p.text.trim() ? '' : 'disabled'}>Create</button></div>
  </div></div>`;
  }
  function xMenuHtml() {
    const m = X.menu;
    if (!m) return '';
    // SR6: the pull destination picker — works with or without the create
    // popup open, since pulling an item is independent of it.
    if (m.kind === 'dest') {
      // D3: the bound sense first (a drawer sense already made one), else a
      // new sense; then merge targets; Unsorted only for an example.
      const used = E.sx.used[m.srcKey]; const isEx = !!(m.pay && m.pay.ex);
      let bound = m.pay && E.sx.bind[m.pay.bk]; if (bound && !sCard(bound)) bound = null;
      const items = [];
      if (bound) {
        const bn = circ(sIdx(bound) + 1);
        items.push(`<button class="mi act" data-act="x-destto" data-v="${bound}">${ic('into')}<span class="tx"><b>Append to ${bn}</b><small>the sense this expression already made</small></span></button>`);
        items.push(`<button class="mi" disabled>${ic('plus')}<span class="tx"><b>New sense</b><small>already made ${bn}</small></span></button>`);
      } else {
        items.push(`<button class="mi act" data-act="x-destto" data-v="new">${ic('plus')}<span class="tx"><b>New sense ${circ(E.f.senses.length + 1)}</b><small>pills, complement${isEx ? ' and this example' : ''}</small></span></button>`);
      }
      const others = E.f.senses.filter((s2) => s2._id !== bound);
      if (others.length) items.push('<div class="mh">Merge into</div>');
      others.forEach((s2) => items.push(`<button class="mi" data-act="x-destto" data-v="${s2._id}" ${used === s2._id ? 'disabled' : ''}><span class="nn">${sIdx(s2._id) + 1}</span><span class="tx"><b>${esc(headText(s2.definition) || '—')}</b>${used === s2._id ? '<small>already here</small>' : ''}</span></button>`));
      if (isEx) items.push('<div class="sep"></div>', `<button class="mi" data-act="x-destto" data-v="tray" ${used === 'tray' ? 'disabled' : ''}>${ic('tray')}<span class="tx"><b>Unsorted</b><small>${used === 'tray' ? 'already here' : 'example only, no sense data'}</small></span></button>`);
      if (S.vp === 'desktop' && m.at) return `<div class="mscrim" data-act="x-mclose"></div><div class="menu ${m.at.up ? 'up' : ''}" style="left:${m.at.x}px;top:${m.at.y}px;z-index:60">${items.join('')}</div>`;
      return `<div class="sheetwrap" style="z-index:60"><div class="scrim" data-act="x-mclose"></div><div class="sheet" role="dialog"><div class="grab"></div><div class="acts">${items.join('')}</div></div></div>`;
    }
    const p = X.pop;
    if (!p) return '';
    const pos = `left:${m.at.x}px;top:${m.at.y}px;z-index:60`;
    if (m.kind === 'from') {
      const gs = xGroups().filter((g) => !p.keys.includes(g.k));
      return `<div class="menu from ${m.at.up ? 'up' : ''}" style="${pos};width:${m.at.w}px">${gs.map((g) => {
        const dc = g.cands.find((c) => xFirst(c));
        return `<button class="mi" data-act="x-mfrom" data-v="${esc(g.k)}"><span class="tx"><b>${esc(g.cands[0].text)}</b><small>${esc(dc ? xFirst(dc) : '')}</small></span></button>`;
      }).join('')}</div>`;
    }
    const opts = m.kind === 'type' ? TYPES : ['', ...POS]; const cur = m.kind === 'type' ? p.type : p.pos;
    return `<div class="menu ${m.at.up ? 'up' : ''}" style="${pos}">${opts.map((o, i) => `<button class="mi ${(m.kind === 'type' && i > 1) || o === '' ? 'dim' : ''}" role="menuitemradio" aria-checked="${o === cur}" data-act="x-pick" data-v="${esc(o)}"><span class="ck">${o === cur ? ic('check', 's') : ''}</span>${esc(o || '—')}</button>`).join('')}</div>`;
  }
  function xEnsure() { if (!xL('x-lyS')) xLayer.innerHTML = '<div id="x-lyS"></div><div id="x-lyP"></div><div id="x-lyM"></div>'; }
  function xFlags() {
    app.classList.toggle('popopen', !!X.pop);
    app.classList.toggle('drw', S.vp === 'desktop' && X.open);
    const w = xLayer.querySelector('.xdw'); if (w) w.classList.toggle('side', S.vp === 'desktop' && X.open);
  }
  function renderXSheet() { xEnsure(); xL('x-lyS').innerHTML = X.open && E ? xSheetHtml() : ''; X.anim = false; xFlags(); }
  function renderXList() { const b = xL('xlist'); if (!b) return; const t = b.scrollTop; b.innerHTML = xListHtml(); b.scrollTop = t; }
  function renderXPop(anim = false) { xEnsure(); xL('x-lyP').innerHTML = X.pop ? xPopHtml(anim) : ''; xFlags(); }
  function renderXMenu() { xEnsure(); xL('x-lyM').innerHTML = xMenuHtml(); }
  function xDataChanged() { if (X.open && !X.xdr) renderXList(); }
  function xOpen() {
    if (!E) return;
    S.sheet = null; S.sact = null; S.spop = null; S.pick = null;
    X.open = true; X.anim = true;
    if (!X.group) X.group = (settings().expressions || {}).grouping === 'expression' ? 'expression' : 'provider';
    // SM34: expressions are fetched when the drawer opens.
    const st = E.cands.expressions; const q = defaultQuery('expressions');
    if (!st || !st.fetched || st.q !== q) fetchKind('expressions', { q });
    loadIdKeys(true);
    render();
    renderXSheet();
  }
  function xClose() {
    if (!X.open && !X.pop) return;
    X.open = false; X.pop = null; X.menu = null; X.undo = null; X.xdr = null;
    xLayer.innerHTML = '';
    xFlags();
    if (S.playKey === 'xpop') stopAudio();
  }
  function xRenumber() { const box = xL('x_sns'); if (box) box.querySelectorAll(':scope > .sn > .snh > .nn').forEach((n, i) => { n.textContent = i + 1; }); }
  // Patch the popup's fields from X.pop — nothing is re-rendered.
  function xSync() {
    const p = X.pop; if (!p) return;
    const tp = xL('x_type'); if (tp) tp.innerHTML = `${esc(p.type)} ${ic('caret')}`;
    const pf = xL('x_posf'); if (pf) pf.hidden = !POS_TYPES.includes(p.type);
    const pb = xL('x_pos'); if (pb) { pb.classList.toggle('none', !p.pos); pb.querySelector('span').textContent = p.pos || 'part of speech'; }
    const af = xL('x_audf'); if (af) af.hidden = !p.audio;
    const au = xL('x_aud'); if (au) { au.classList.toggle('off', p.noAudio); au.querySelector('[data-act="x-noaud"]').setAttribute('aria-pressed', String(p.noAudio)); }
    xRenumber();
  }
  const xSenseEl = (id) => xLayer.querySelector(`#x_sns [data-s="${CSS.escape(id)}"]`);
  function xRefreshSense(id) {
    const p = X.pop; const i = p.senses.findIndex((x) => x.id === id); const el = xSenseEl(id);
    if (i >= 0 && el) el.outerHTML = xSenseRow(p.senses[i], i);
  }
  const xFind = (id) => (X.pop ? X.pop.senses.find((x) => x.id === id) : null);
  // SM37: the audio row's bytes come from `/tts` for that expression — one
  // request when the popup gets audio, the bytes themselves on ▶.
  async function xFetchAudio() {
    const P0 = X.pop;
    if (!P0 || !P0.audio || P0.aud) return;
    P0.aud = { st: 'ld' };
    const r = await enrich('tts', P0.audioProv, { query: P0.audioText, lang: 'nb' }, false);
    if (X.pop !== P0) return;
    const cs = r.status === 200 && r.body && Array.isArray(r.body.candidates) ? r.body.candidates.filter((x) => x.sha256) : [];
    const hit = cs.find((x) => identityKey(x.transcript) === identityKey(P0.audioText)) || cs[0];
    P0.aud = hit ? { st: 'ready', sha: hit.sha256 } : { st: 'none' };
  }
  async function xPlay() {
    const P0 = X.pop; const el = xL('x_aud');
    if (!P0 || !el) return;
    if (S.playKey === 'xpop') { stopAudio(); el.classList.remove('playing'); return; }
    if (!P0.aud || P0.aud.st === 'ld') { toast('Still looking for the recording…'); return; }
    if (!P0.aud.sha) { toast('No recording found for this expression'); return; }
    if (!P0.aud.url) {
      try {
        const buf = await (await fetch(previewUrl(P0.aud.sha), { cache: 'no-store' })).arrayBuffer();
        P0.aud.url = URL.createObjectURL(new Blob([buf]));
        try {
          const AC = window.AudioContext || window.webkitAudioContext; const ctx = new AC();
          const dec = await ctx.decodeAudioData(buf.slice(0)); if (ctx.close) ctx.close();
          const data = dec.getChannelData(0); const step = Math.max(1, Math.floor(data.length / 64)); const pk = [];
          for (let i = 0; i < 64; i += 1) { let m = 0; for (let j = 0; j < step; j += 1) { const v = Math.abs(data[i * step + j] || 0); if (v > m) m = v; } pk.push(m); }
          const mx = Math.max(...pk) || 1; P0.aud.peaks = pk.map((v) => v / mx); P0.aud.dur = dec.duration;
          const wv = xL('x_wv'); if (wv && X.pop === P0) wv.innerHTML = xWave(P0.aud.peaks);
        } catch { /* plays without a waveform */ }
      } catch { toast('Could not load the recording'); return; }
    }
    if (X.pop !== P0) return;
    stopAudio();
    PREVIEW.src = P0.aud.url; S.playKey = 'xpop';
    el.style.setProperty('--pd', `${(P0.aud.dur || 1.3).toFixed(2)}s`);
    el.classList.remove('playing'); void el.offsetWidth; el.classList.add('playing');
    PREVIEW.play().catch(() => { S.playKey = null; el.classList.remove('playing'); toast('Could not play that recording'); });
  }
  PREVIEW.addEventListener('ended', () => { const el = xL('x_aud'); if (el) el.classList.remove('playing'); });
  function xStartPop(k) {
    const u = xUnion(k);
    if (!u) return;
    // SR9: the popup always defaults to type `expression`, whether or not
    // the candidate carries a part of speech (replaces SM37/SM6).
    X.pop = { keys: [k], text: u.text, type: 'expression', pos: u.pos, audio: u.audio, audioText: u.audioText, audioProv: u.audioProv, noAudio: false, senses: u.senses, aud: null };
    X.menu = null; X.undo = null;
    renderXPop(true); renderXMenu(); renderXList();
    xFetchAudio();
  }
  function xClosePop() {
    X.pop = null; X.menu = null; X.undo = null;
    if (S.playKey === 'xpop') stopAudio();
    renderXPop(); renderXMenu(); renderXList();
    if (toastEl.dataset.x === 'undo') { toastEl.classList.remove('on', 'act'); delete toastEl.dataset.x; }
  }
  // A toast with one action: "Merged … · Undo", "Created · Open".
  function toastAct(msg, label, act, v, tag) {
    toastEl.innerHTML = `<span>${esc(msg)}</span><span class="sepd">·</span><button data-act="${act}" data-v="${esc(v || '')}">${esc(label)}</button>`;
    toastEl.dataset.x = tag || '';
    toastEl.classList.add('on', 'act');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastEl.classList.remove('on', 'act'); delete toastEl.dataset.x; }, 5000);
  }
  // SM38: a merge appends the row's senses and fills PoS or audio only if
  // the popup has none; Undo restores the popup exactly.
  function xMerge(k) {
    const p = X.pop;
    if (!p || p.keys.includes(k)) return;
    const u = xUnion(k);
    if (!u) return;
    X.undo = { k, pos: p.pos, audio: p.audio, audioText: p.audioText, audioProv: p.audioProv, ids: u.senses.map((x) => x.id) };
    const start = p.senses.length;
    p.keys.push(k); p.senses.push(...u.senses);
    if (!p.pos && u.pos) p.pos = u.pos;
    if (!p.audio && u.audio) { p.audio = true; p.audioText = u.audioText; p.audioProv = u.audioProv; }
    const box = xL('x_sns');
    if (box) {
      box.insertAdjacentHTML('beforeend', u.senses.map((x, i) => xSenseRow(x, start + i)).join(''));
      u.senses.forEach((x) => { const el = xSenseEl(x.id); if (el) el.classList.add('fading'); });
      const f1 = u.senses[0] && xSenseEl(u.senses[0].id); if (f1 && f1.scrollIntoView) f1.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
    X.menu = null; renderXMenu(); xSync(); renderXList();
    xFetchAudio();
    toastAct(`Merged ${u.text}`, 'Undo', 'x-undo', '', 'undo');
  }
  function xUndo() {
    const p = X.pop; const u = X.undo;
    toastEl.classList.remove('on', 'act'); delete toastEl.dataset.x;
    if (!p || !u) return;
    p.senses = p.senses.filter((x) => !u.ids.includes(x.id));
    u.ids.forEach((id) => { const el = xSenseEl(id); if (el) el.remove(); });
    p.keys = p.keys.filter((x) => x !== u.k); p.pos = u.pos; p.audio = u.audio; p.audioText = u.audioText; p.audioProv = u.audioProv;
    X.undo = null;
    xSync(); renderXList();
  }
  // SM39: a separate DRAFT note of the chosen type, origin manual; the
  // current note is untouched.
  async function xCreate() {
    const P0 = X.pop;
    if (!P0) return;
    const text = P0.text.trim();
    if (!text) return;
    const btn = xL('x_create'); if (btn) btn.disabled = true;
    const body = { text, type: P0.type, source_lang: 'no', status: 'draft', origin: 'manual' };
    if (POS_TYPES.includes(P0.type) && P0.pos) body.pos = P0.pos;
    if ((TYPE_FIELDS[P0.type] || []).includes('senses')) {
      body.senses = P0.senses.map((x) => cleanSense({ definition: x.def, complement: x.complement, provider: x.provider, examples: x.examples.map(({ id, ...e }) => e) })).filter((x) => !senseIsBlank(x));
    }
    if (P0.audio && !P0.noAudio) {
      if (P0.aud && P0.aud.st === 'ld') { await new Promise((res) => { const t = setInterval(() => { if (!P0.aud || P0.aud.st !== 'ld') { clearInterval(t); res(); } }, 100); }); }
      if (P0.aud && P0.aud.sha) {
        const r = await api('/api/enrich/tts/use', jsonReq('POST', { sha256: P0.aud.sha }));
        if (r.status === 200 && r.body && r.body.sha256) body.audio_blob = r.body.sha256;
      }
    }
    const r = await api('/api/notes', jsonReq('POST', body));
    if (X.pop !== P0) return;
    if (r.status !== 201) { if (btn) btn.disabled = false; toast(errMsg(r, 'Could not create the note')); return; }
    const k = identityKey(text);
    if (!X.ids) X.ids = new Map();
    if (k) X.ids.set(k, { id: r.body.id, text: r.body.text, type: r.body.type, key: k });
    X.fresh = k;
    X.pop = null; X.menu = null; X.undo = null;
    if (S.playKey === 'xpop') stopAudio();
    renderXPop(); renderXMenu(); renderXList();
    scheduleRender(); // the pill's count
    toastAct('Created', 'Open', 'x-open', r.body.id, 'open');
  }
  function xAnchor(b, w = 190, h = 240) {
    const r = b.getBoundingClientRect(); const a = app.getBoundingClientRect();
    const x = Math.max(8, Math.min(r.left - a.left, a.width - w - 8));
    const below = r.bottom - a.top + 4;
    const up = below + h > a.height - 8 && r.top - a.top - 4 - h > 8;
    return { x, y: up ? r.top - a.top - 4 : Math.max(8, Math.min(below, a.height - h - 8)), up, w };
  }
  function xFocusEd(k) { const el = xLayer.querySelector(`[data-ed="${CSS.escape(k)}"]`); if (el) { el.focus(); placeCaret(el, null); } }
  function xClick(e) {
    const b = e.target.closest('[data-act]');
    if (e.target.closest('[contenteditable]') && !b) return;
    if (X.menu && !e.target.closest('.menu, .acts') && !(b && b.dataset.act === 'x-pmenu')) { X.menu = null; renderXMenu(); if (!b) return; }
    if (!b || b.disabled) return;
    const a = b.dataset.act; const v = b.dataset.v; const c = b.dataset.c;
    switch (a) {
      case 'x-drawer': if (X.open) { xClose(); } else xOpen(); return;
      case 'x-close': xClose(); return;
      case 'x-grp': X.group = v; xLayer.querySelectorAll('#xgrp button').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.v === v))); renderXList(); return;
      case 'x-sgrp': X.group = v; patchSection('expressions', { grouping: v }, 'expressions'); return;
      case 'x-create': xStartPop(v); return;
      case 'x-open': xClose(); toastEl.classList.remove('on', 'act'); go(`notes/${v}`); return;
      case 'x-pclose': xClosePop(); return;
      case 'x-pmenu': {
        if (X.menu && X.menu.kind === v) X.menu = null;
        else X.menu = { kind: v, at: v === 'from' ? xAnchor(b, Math.min(300, app.getBoundingClientRect().width - 24), 340) : xAnchor(b, 190, v === 'pos' ? 320 : 200) };
        renderXMenu(); return;
      }
      case 'x-pick': if (X.menu.kind === 'type') X.pop.type = v; else X.pop.pos = v; X.menu = null; renderXMenu(); xSync(); return;
      case 'x-mfrom': case 'x-merge': xMerge(v); return;
      case 'x-undo': xUndo(); return;
      case 'x-go': xCreate(); return;
      case 'x-play': xPlay(); return;
      case 'x-noaud': X.pop.noAudio = !X.pop.noAudio; if (X.pop.noAudio && S.playKey === 'xpop') { stopAudio(); const el = xL('x_aud'); if (el) el.classList.remove('playing'); } xSync(); return;
      case 'x-paddsense': {
        const x = xSense({ def: { nb: '' } }, ''); X.pop.senses.push(x);
        xL('x_sns').insertAdjacentHTML('beforeend', xSenseRow(x, X.pop.senses.length - 1));
        xFocusEd(`xdef:${x.id}:nb`); return;
      }
      case 'x-sdel': {
        X.pop.senses = X.pop.senses.filter((x) => x.id !== c);
        const el = xSenseEl(c); if (el) el.remove(); xRenumber(); return;
      }
      case 'x-ldel': { const x = xFind(c); if (x) delete x.def[b.dataset.l]; xRefreshSense(c); return; }
      case 'x-addlang': { const x = xFind(c); if (x) x.def[b.dataset.l] = []; xRefreshSense(c); xFocusEd(`xdef:${c}:${b.dataset.l}`); return; }
      // ---- SR6/SR11: pulling a sense line or example into a sense, and the
      // drawer's own shared/per-provider query.
      case 'x-pull': {
        // D7: the payload is resolved now, when the menu opens.
        const cut = v.indexOf(':'); const pay = resolveTake(v.slice(0, cut), v.slice(cut + 1));
        if (!pay) { toast('That expression is no longer in the list — nothing to add'); renderXList(); return; }
        X.menu = { kind: 'dest', srcKey: v, pay, at: S.vp === 'desktop' ? xAnchor(b, 230, 280) : null }; renderXMenu(); return;
      }
      case 'x-mclose': X.menu = null; renderXMenu(); return;
      case 'x-destto': {
        const m = X.menu; X.menu = null; renderXMenu();
        if (!m || m.kind !== 'dest') return;
        xPerformPull(m, v === 'tray' ? 'tray' : v === 'new' ? `gap:${E.f.senses.length}` : `card:${v}`);
        return;
      }
      case 'x-rerun': {
        const st = E.cands.expressions;
        if (st) { st.edited = st.q !== defaultQuery('expressions'); fetchKind('expressions', { force: true }).then(() => renderXSheet()); }
        renderXSheet(); return;
      }
      case 'x-pqedit': { const st = E.cands.expressions; if (st) st.pqOpen[b.dataset.p] = !st.pqOpen[b.dataset.p]; renderXList(); return; }
      case 'x-pqreset': { const st = E.cands.expressions; if (st) { delete st.pq[b.dataset.p]; st.pqOpen[b.dataset.p] = false; fetchKind('expressions', { only: b.dataset.p }).then(() => renderXList()); } renderXList(); return; }
      case 'x-prerun': { const st = E.cands.expressions; if (st) fetchKind('expressions', { only: b.dataset.p, force: true }).then(() => renderXList()); renderXList(); return; }
      case 'x-exadd': {
        const x = xFind(c); if (!x) return;
        const ex = { id: `xe${++xSeq}`, nb: '' }; x.examples.push(ex);
        const exl = xLayer.querySelector(`#x_sns [data-s="${CSS.escape(c)}"] .exl`); if (exl) exl.insertAdjacentHTML('beforeend', xExHtml(x, ex));
        xFocusEd(`xex:${c}:${ex.id}`); return;
      }
      case 'x-exdel': {
        const x = xFind(c); if (x) x.examples = x.examples.filter((ex) => ex.id !== b.dataset.e);
        const row = b.closest('.ex2'); if (row) row.remove();
        const n = xSenseEl(c) && xSenseEl(c).querySelector('.smt .exn'); if (n && x) { if (x.examples.length) n.textContent = `+${x.examples.length}`; else n.remove(); }
        return;
      }
      default:
    }
  }
  // SR6/SR6's pull mapping and the generic sense-drop machinery share this
  // (sPerform's `sugex`/`rl`/`rex` branch does the same for a drag).
  function xPerformPull(m, z) {
    if (!E) return;
    const cut = m.srcKey.indexOf(':');
    sPerform({ kind: m.srcKey.slice(0, cut), key: m.srcKey.slice(cut + 1), pay: m.pay }, z);
    render();
    renderXList();
  }
  function xInput(e) {
    const el = e.target;
    if (el.id === 'x_text' && X.pop) {
      X.pop.text = el.value.replace(/\n/g, ' ');
      if (el.value !== X.pop.text) el.value = X.pop.text;
      const d = xL('xdup'); if (d) d.innerHTML = xDupHtml();
      const cr = xL('x_create'); if (cr) cr.disabled = !X.pop.text.trim();
      return;
    }
    const f = el.dataset && el.dataset.f;
    if (f === 'xq') { const st = E && E.cands.expressions; if (st) { st.q = el.value; st.edited = true; } return; }
    if (f === 'xpq') { const st = E && E.cands.expressions; if (st) st.pq[el.dataset.p] = el.value; return; }
    const ed = el.closest && el.closest('[data-ed]');
    if (!ed || !X.pop) return;
    const [k, c, x] = ed.dataset.ed.split(':'); const t = ed.textContent; const f2 = xFind(c);
    if (!f2) return;
    if (k === 'xdef') f2.def[x] = t.split(',').map((v) => v.trim()).filter(Boolean);
    else if (k === 'xex') { const ex = f2.examples.find((y) => y.id === x); if (ex) ex.nb = t; }
    else if (k === 'xcpl') f2.complement = t.trim();
  }
  // Drawer rows dragged onto the popup (desktop, SM38).
  xLayer.addEventListener('dragstart', (e) => {
    const r = e.target.closest && e.target.closest('[data-xm]');
    if (!r || !X.pop) return;
    e.stopPropagation();
    X.xdr = r.dataset.xm; e.dataTransfer.effectAllowed = 'copy'; e.dataTransfer.setData('text/plain', X.xdr);
    setTimeout(() => r.classList.add('dragsrc'), 0);
  });
  xLayer.addEventListener('dragover', (e) => {
    if (!X.xdr) return;
    const xd = e.target.closest && e.target.closest('.xd'); const cur = xLayer.querySelector('.xd');
    if (xd) { e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; xd.classList.add('over'); } else if (cur) cur.classList.remove('over');
  });
  xLayer.addEventListener('drop', (e) => {
    if (!X.xdr) return;
    const xd = e.target.closest && e.target.closest('.xd'); const k = X.xdr; X.xdr = null;
    xLayer.querySelectorAll('.xd.over,.dragsrc').forEach((x) => x.classList.remove('over', 'dragsrc'));
    if (xd) { e.preventDefault(); xMerge(k); }
  });
  xLayer.addEventListener('dragend', () => {
    if (X.xdr === null && !xLayer.querySelector('.xd.over,.xr.dragsrc')) return;
    X.xdr = null; xLayer.querySelectorAll('.xd.over,.xr.dragsrc').forEach((x) => x.classList.remove('over', 'dragsrc'));
  });
  xLayer.addEventListener('scroll', (e) => { if (X.menu && !(e.target.closest && e.target.closest('.menu'))) { X.menu = null; renderXMenu(); } }, true);
  // SR11: Enter in the drawer's shared or per-provider query re-asks it.
  xLayer.addEventListener('keydown', (e) => {
    const t = e.target; if (e.key !== 'Enter' || !t.dataset) return;
    if (t.dataset.f === 'xq') { e.preventDefault(); xL('xshq')?.closest('.shq')?.querySelector('[data-act="x-rerun"]')?.click(); }
    else if (t.dataset.f === 'xpq') { e.preventDefault(); xLayer.querySelector(`[data-act="x-prerun"][data-p="${CSS.escape(t.dataset.p)}"]`)?.click(); }
  });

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
      // refurbishing-fixes follow-up: a replacement draft may be of any type —
      // the ready note keeps its own (server `_replace_from_draft`).
      api(`/api/notes/authoring${qs({ status: 'draft', source_lang: rf.lang, q: rf.q.trim(), sort: 'updated_desc', limit: 200 })}`),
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
      rows = `<div class="rfempty"><b>No drafts to replace it with.</b><small>${qt(away.text)} is ready, so it can only leave by being replaced — and there is no draft to replace it with. Capture or create one first, or keep both notes as they are.</small></div>`;
    } else {
      const list = rf.rows.filter((o) => !md.participants.includes(o.id));
      rows = `<div class="srch" style="padding-top:2px"><label class="box">${ic('search')}<input class="in" data-f="rq" placeholder="Search drafts" aria-label="Search drafts" value="${esc(rf.q)}"></label></div>
        <div class="rfhint">Drafts of every type — ${qt(away.text)} stays a ${esc(away.type)} and takes the picked draft's content.</div>
        <div class="rfl">${list.map((o) => {
    const on = !!rf.draft && rf.draft.id === o.id;
    const tr = glossOf(o) || 'no translation';
    return `<div class="cd rf ${on ? 'sel' : ''}" data-act="pickdraft" data-v="${esc(o.id)}"><div class="v"><b>${esc(o.text)}</b><small>${esc([o.type !== away.type ? o.type : '', o.pos || '—', tr].filter(Boolean).join(' · '))}</small></div><span class="ad ${o.audio_blob ? '' : 'off'}" title="${o.audio_blob ? 'has audio' : 'no audio'}">${ic('snd')}</span><button class="use ${on ? 'done' : ''}" data-act="pickdraft" data-v="${esc(o.id)}">${on ? `${ic('check', 's')} Picked` : 'Pick'}</button></div>`;
  }).join('') || `<div class="none">No ${esc(away.type)} draft matches “${esc(rf.q)}”</div>`}</div>`;
    }
    const C = rf && rf.draft;
    return `<div class="mstep warn"><span class="n">3</span>Replace ${qt(away.text)}</div>
      <div class="rfwhy"><b>${qt(away.text)}</b> can't be deleted — it may already be a card on your phone. Replace it with a draft instead:</div>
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
    // NA6 / D176: one verb — a ready note merged away is REPLACED.
    const label = md.awayReady
      ? `Merge ${fields} into “${esc(md.keep.text)}”${C ? ` · replace “${esc(md.away.text)}” with “${esc(C.text)}”` : ''}`
      : `Merge ${fields} · keep “${esc(md.keep.text)}”`;
    const disabled = md.awayReady && !C;
    let why = '';
    if (disabled) why = refillAny(sh, md) ? `Pick a draft to replace ${qt(md.away.text)} first.` : `Nothing to replace ${qt(md.away.text)} with — the merge can't run.`;
    return { cnt, chosen, label, disabled, why, C };
  }
  function confirmHtml(sh, md) {
    const ci = commitInfo(sh, md);
    if (!sh.confirm || !ci.C) return '';
    return `<div class="cfw"><div class="cf" role="alertdialog" aria-label="Merge and replace?"><h4>Merge and replace?</h4><ol>
      <li><b>${qt(md.keep.text)}</b> takes ${ci.cnt} field${ci.cnt === 1 ? '' : 's'} from ${qt(md.away.text)} — ${esc(ci.chosen.map(([, l]) => l.toLowerCase()).join(', ') || 'nothing')}.</li>
      <li><b>${qt(md.away.text)}</b> (ready) is rewritten with everything from draft <b>${qt(ci.C.text)}</b>. It keeps its id, so card progress on the phone is kept but shows the new content.</li>
      <li>Draft <b>${qt(ci.C.text)}</b> is deleted. This cannot be undone.</li></ol>
      <div class="two"><button data-act="cfno">Cancel</button><button class="go" data-act="cfyes">Merge &amp; replace</button></div></div></div>`;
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
      const why = (o.reasons || []).map((x) => x.label).filter(Boolean);
      let html = `<div class="sim"><div class="simt"><b>${esc(o.text)}</b><small><span class="st ${o.status}">${o.status}</span> · ${esc(o.type)}${o.pos ? ` · ${esc(o.pos)}` : ''}${why.length ? ` · <span class="rsn">${esc(why.join(', '))}</span>` : ''}</small></div>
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
          <div class="dirnote"><b>${esc(md.keep.text)}</b> survives. Take from <b>${esc(md.away.text)}</b>${into ? '' : ' (this note)'}, which is then ${md.awayReady ? 'replaced' : 'deleted'}.</div>
          ${takesHtml(sh, md, `take:${o.id}`)}
          ${md.awayReady ? refillStep(sh, md) : ''}
          ${ci.why && !blocked ? `<div class="mwhy">${ci.why}</div>` : ''}
          <button class="pri mergebtn" data-act="merge" data-v="${esc(o.id)}" ${blocked || ci.disabled || sh.busy ? 'disabled' : ''}>${sh.busy ? 'Merging…' : ci.label}</button>`;
        extra = confirmHtml(sh, md);
      }
      return `${html}</div>`;
    }).join('');
    // NA6 / D176: any note can be a merge partner, not only a related one.
    const mwith = E.id ? `<button class="mwith" data-act="mwith">${ic('search')} Merge with…</button>` : '';
    return sheetShell('Similar notes', 'Similar notes', `<div class="shb">${body || '<div class="none">No similar notes</div>'}${mwith}<div class="shf">Text and inflections are joined with “ / ” (inflections slot by slot). Translations, senses and unsorted examples are added. IPA, audio, headword and part of speech replace the survivor's value.</div></div>`, '', extra);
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
      <div class="dirnote"><b>${esc(md.keep.text)}</b> survives. Take from <b>${esc(md.away.text)}</b>, which is then ${md.awayReady ? 'replaced' : 'deleted'}.</div>
      <div class="mstep"><span class="n">2</span>Take from ${qt(md.away.text)}</div>${takesHtml(sh, md, `take:${md.awayId}`)}
      <div class="shf" style="padding-top:8px">Text and inflections are joined with “ / ” (inflections slot by slot). Translations, senses and unsorted examples are added. IPA, audio, headword and part of speech replace the survivor's value.</div>
      ${md.awayReady ? refillStep(sh, md) : ''}</div>`;
    const foot = `<div class="shfoot col">${ci.why ? `<div class="why">${ci.why}</div>` : ''}<button class="pri" data-act="mcommit" ${ci.disabled || sh.busy ? 'disabled' : ''}>${sh.busy ? 'Merging…' : ci.label}</button></div>`;
    return sheetShell('Merge', editorSrc ? 'Similar notes · merge' : 'Merge duplicates', inner, foot, confirmHtml(sh, md), sh.from === 'mwith' ? 'mwback' : '');
  }
  const pickAway = (sh, keep) => sh.ids.find((id) => id !== keep && sh.notes[id] && sh.notes[id].status === 'draft') || sh.ids.find((id) => id !== keep);

  /* ---------------------------------- NA6: merge with any note (D176) -- */
  // mockups/merge-any-and-type-move.html A2-A4: the Similar notes sheet's
  // last row opens a search over ALL notes; a pick opens the same merge
  // sheet the identical-note banner opens, for that pair. Every merge rule
  // (direction, takes, replacing a ready note merged away) is unchanged.
  let mwTimer;
  function openMwith(q) {
    S.sheet = { kind: 'mwith', anim: true, q: q || '', rows: null, seq: 0 };
    fetchMwith(S.sheet);
    render();
    app.querySelector('[data-f="mwq"]')?.focus();
  }
  async function fetchMwith(sh) {
    const seq = ++sh.seq;
    const q = sh.q.trim();
    const r = await api(`/api/notes/authoring${qs({ q, sort: q ? 'best' : 'updated_desc', limit: 50 })}`);
    if (S.sheet !== sh || seq !== sh.seq) return;
    sh.rows = r.status === 200 ? (r.body.notes || []).filter((n) => !E || n.id !== E.id) : [];
    scheduleRender();
  }
  function mwithSheet() {
    const sh = S.sheet;
    const rows = sh.rows === null ? '<div class="rfhint">Searching…</div>'
      : sh.rows.map((o) => `<button class="nrow" data-act="mwpick" data-v="${esc(o.id)}"><div class="ntop"><span class="nhw">${esc(o.text)}</span><span class="sdot ${o.status}" title="${o.status}"></span></div><div class="nsub">${esc([o.type, o.pos].filter(Boolean).join(' · '))}</div></button>`).join('')
        || '<div class="none">No notes match.</div>';
    return sheetShell('Merge with', 'Merge with', `<label class="shq">${ic('search')}<input class="in" data-f="mwq" value="${esc(sh.q)}" placeholder="Search notes" aria-label="Search notes" spellcheck="false"></label>
      <div class="shb"><div class="nlist">${rows}</div></div>`, '', '', 'mwback');
  }
  function openMergeWith(o) {
    const openReady = E.stored && E.stored.status === 'ready';
    // The mockup's default (A4): a ready partner survives a draft open note;
    // otherwise the open note survives (a ready one is never merged away by
    // default, and a stored draft marked Ready unsaved cannot be).
    const keep = o.status === 'ready' && !openReady && !mergeOutBlocked() ? o.id : E.id;
    const away = keep === E.id ? o.id : E.id;
    S.sheet = { kind: 'merge', src: 'editor', from: 'mwith', mq: (S.sheet && S.sheet.q) || '', anim: true, notes: { [o.id]: o }, other: o.id, ids: [E.id, o.id], keep, away, take: {}, rf: null, confirm: false, busy: false };
    retake(S.sheet);
    render();
  }

  /* ------------------------- NA6: Move / Replace a ready note (D176) -- */
  // mockups/merge-any-and-type-move.html B2-B6 (a ready note's type change
  // MOVES its content into a new draft of the new type) and C2-C6 (Delete
  // on a ready note REPLACES it). Both pick a same-type, same-language draft
  // with the merge's replace picker data (`rf`, fetchRefill) and ask once.
  const storedOf = () => E.stored || {};
  function openRp(kind, to) {
    const st = storedOf();
    S.menu = null; S.confirm = null; S.pick = null;
    const rf = { awayId: E.id, type: st.type, lang: st.source_lang || 'no', q: '', rows: null, baseRows: [], sameTotal: 0, other: 0, draft: null, seq: 0 };
    S.sheet = { kind, to: to || null, anim: true, rf, confirm: false, busy: false };
    fetchRefill(rf, true);
    render();
  }
  function rpSheet() {
    const sh = S.sheet; const rf = sh.rf; const st = storedOf();
    const name = st.text || E.f.text; const type = st.type;
    if (sh.kind === 'back') return backSheet(sh, rf, name, type);
    const move = sh.kind === 'move';
    const C = rf.draft;
    const list = rf.rows === null ? null : rf.rows.filter((o) => o.id !== E.id);
    const empty = rf.rows !== null && !rf.baseRows.some((o) => o.id !== E.id) && rf.sameTotal <= rf.baseRows.length;
    let rows;
    if (rf.rows === null) rows = '<div class="rfhint">Loading drafts…</div>';
    else if (empty) rows = `<div class="rfempty"><b>No drafts to replace it with.</b><small>Capture or create one first.</small></div>`;
    else {
      rows = `<div class="srch" style="padding-top:2px"><label class="box">${ic('search')}<input class="in" data-f="rq" placeholder="Search drafts" aria-label="Search drafts" value="${esc(rf.q)}" spellcheck="false"></label></div>
        <div class="rfhint">Drafts of every type — ${qt(name)} stays a ${esc(type)} and takes the picked draft's content.</div>
        <div class="rfl">${list.map((o) => {
    const on = !!C && C.id === o.id;
    return `<div class="cd rf ${on ? 'sel' : ''}" data-act="pickdraft" data-v="${esc(o.id)}"><div class="v"><b>${esc(o.text)}</b><small>${esc([o.type !== type ? o.type : '', o.pos || '—', glossOf(o) || 'no translation'].filter(Boolean).join(' · '))}</small></div><span class="ad ${o.audio_blob ? '' : 'off'}" title="${o.audio_blob ? 'has audio' : 'no audio'}">${ic('snd')}</span><button class="use ${on ? 'done' : ''}" data-act="pickdraft" data-v="${esc(o.id)}">${on ? `${ic('check', 's')} Picked` : 'Pick'}</button></div>`;
  }).join('') || `<div class="none">No draft matches “${esc(rf.q)}”</div>`}</div>`;
    }
    const sense = (E.f.senses || [])[0];
    const senseTxt = sense ? [Object.values(cleanDefinition(sense.definition)).map((v) => v.join(', ')).join(' · '), sense.complement || ''].filter(Boolean).join(' ') : '';
    const head = `<div class="sim" style="border:0;padding-bottom:0"><div class="simt"><b>${esc(name)}</b><small><span class="st ready">ready</span> · ${move ? `${esc(type)} → ${esc(sh.to)}` : `${esc(type)}${st.pos ? ` · ${esc(st.pos)}` : ''}`}</small></div></div>`;
    const why = `<div class="rfwhy" ${move ? '' : 'style="padding-top:12px"'}><b>${qt(name)}</b> can't be deleted — it may already be a card on your phone. Replace it with a draft instead:</div>`;
    let inner; let label; let cf = '';
    const sum = (first) => (C ? `<div class="rfsum">${first}
        <div>${ic('rerun')}<span><b>${qt(name)}</b> (ready${move ? ` ${esc(type)}` : ''}) will be rewritten with everything from draft <b>${qt(C.text)}</b></span></div>
        <div>${ic('trash')}<span>draft <b>${qt(C.text)}</b> is deleted</span></div>
        <div>${ic('phone')}<span>card progress on the phone is kept but shows the new content</span></div></div>` : '');
    if (move) {
      inner = `<div class="shb">${head}
        <div class="mstep"><span class="n">1</span>New ${esc(sh.to)} draft</div>
        <div class="cd"><div class="v"><b>${esc(E.f.text)}</b><small>${esc([sh.to, 'draft', senseTxt].filter(Boolean).join(' · '))}</small></div></div>
        <div class="mstep warn"><span class="n">2</span>Replace ${qt(name)}</div>${why}${rows}
        ${sum(`<div>${ic('plus')}<span>new ${esc(sh.to)} draft <b>${qt(E.f.text)}</b> gets everything you see now</span></div>`)}</div>`;
      label = C ? `Move to ${esc(sh.to)} · replace with “${esc(C.text)}”` : `Move to ${esc(sh.to)}`;
      if (sh.confirm && C) {
        cf = `<div class="cfw"><div class="cf" role="alertdialog" aria-label="Move and replace?"><h4>Move and replace?</h4><ol>
          <li>A new ${esc(sh.to)} draft <b>${qt(E.f.text)}</b> is created with everything from this note, unsaved edits included.</li>
          <li><b>${qt(name)}</b> (ready ${esc(type)}) is rewritten with everything from draft <b>${qt(C.text)}</b>. It keeps its id, so card progress on the phone is kept but shows the new content.</li>
          <li>Draft <b>${qt(C.text)}</b> is deleted. This cannot be undone.</li></ol>
          <div class="two"><button data-act="cfno">Cancel</button><button class="go" data-act="rpyes">Move &amp; replace</button></div></div></div>`;
      }
    } else {
      inner = `<div class="shb">${head}${why}${rows}
        ${sum(`<div>${ic('trash')}<span>content of <b>${qt(name)}</b> is discarded</span></div>`)}</div>`;
      label = C ? `Replace with “${esc(C.text)}”` : 'Replace';
      if (sh.confirm && C) {
        cf = `<div class="cfw"><div class="cf" role="alertdialog" aria-label="Replace?"><h4>Replace?</h4><ol>
          <li>The content of <b>${qt(name)}</b> is discarded.</li>
          <li><b>${qt(name)}</b> (ready) is rewritten with everything from draft <b>${qt(C.text)}</b>. It keeps its id, so card progress on the phone is kept but shows the new content.</li>
          <li>Draft <b>${qt(C.text)}</b> is deleted. This cannot be undone.</li></ol>
          <div class="two"><button data-act="cfno">Cancel</button><button class="go" data-act="rpyes">Replace</button></div></div></div>`;
      }
    }
    const whyFoot = C ? '' : empty ? (move ? `Nothing to replace ${qt(name)} with — the move can't run.` : `Nothing to replace ${qt(name)} with — it can't be deleted.`) : `Pick a draft to replace ${qt(name)} first.`;
    const foot = `<div class="shfoot col">${whyFoot ? `<div class="why">${whyFoot}</div>` : ''}<button class="pri" data-act="rpcommit" ${C && !sh.busy ? '' : 'disabled'}>${sh.busy ? (move ? 'Moving…' : 'Replacing…') : label}</button></div>`;
    return sheetShell(move ? 'Move' : 'Replace', move ? `Move to ${esc(sh.to)}` : 'Replace', inner, foot, cf);
  }
  // stabbur-refurbishing-fixes D5/D6: Back to draft. Step 1 picks the
  // same-type draft that takes the ready slot; step 2 states both halves
  // separately before anything is written, and Back returns to the picker.
  function backSheet(sh, rf, name, type) {
    const C = rf.draft;
    const list = rf.rows === null ? null : rf.rows.filter((o) => o.id !== E.id);
    const empty = rf.rows !== null && !rf.baseRows.some((o) => o.id !== E.id) && rf.sameTotal <= rf.baseRows.length;
    let body; let foot;
    if (sh.confirm && C) {
      body = `<div class="shb"><div class="mstep"><span class="n">2</span>What this does</div>
        <div class="halves">
          <div class="half keep"><div class="ht">${ic('phone')}the ready slot keeps its place</div>
            <p><b>${esc(C.text)}</b> is written into the ready note's id. It stays a <b>ready ${esc(type)}</b>${C.type && C.type !== type ? ` (the draft is ${/^[aeiou]/.test(C.type) ? 'an' : 'a'} ${esc(C.type)})` : ''}, keeps its slot, and the card on your phone keeps its progress — it just shows ${qt(C.text)} from now on. You stay on this note.</p></div>
          <div class="half new"><div class="ht">${ic('plus')}a new draft is created</div>
            <p>Everything ${qt(name)} holds now — text, headword, paradigm, senses, audio, unsaved edits included — leaves as a <b>brand-new ${esc(type)} draft</b> for rework — open it from the message afterwards.</p></div>
        </div>
        <div class="halffoot">${ic('trash')}<span>The draft <b>${esc(C.text)}</b> is consumed: its own row is deleted, exactly as a replace does.</span></div></div>`;
      foot = `<div class="shfoot"><div class="fr"><button class="sec" data-act="cfno">${ic('back')}Back</button><button class="pri" data-act="rpyes" ${sh.busy ? 'disabled' : ''}>${sh.busy ? 'Working…' : 'Back to draft'}</button></div></div>`;
    } else {
      let rows;
      if (rf.rows === null) rows = '<div class="rfhint">Loading drafts…</div>';
      else if (empty) rows = `<div class="rfempty"><b>No drafts to replace it with.</b><small>${qt(name)} is ready, so it can only leave by being replaced — and there is no draft to replace it with. Capture or create one first, or keep the note as it is.</small></div>`;
      else {
        rows = `<div class="srch" style="padding-top:2px"><label class="box">${ic('search')}<input class="in" data-f="rq" placeholder="Search drafts" aria-label="Search drafts" value="${esc(rf.q)}" spellcheck="false"></label></div>
        <div class="rfhint">Drafts of every type — ${qt(name)} stays a ${esc(type)} and takes the picked draft's content.</div>
        <div class="rfl">${list.map((o) => {
    const on = !!C && C.id === o.id;
    return `<div class="cd rf ${on ? 'sel' : ''}" data-act="pickdraft" data-v="${esc(o.id)}"><div class="v"><b>${esc(o.text)}</b><small>${esc([o.type !== type ? o.type : '', o.pos || '—', glossOf(o) || 'no translation'].filter(Boolean).join(' · '))}</small></div><span class="ad ${o.audio_blob ? '' : 'off'}" title="${o.audio_blob ? 'has audio' : 'no audio'}">${ic('snd')}</span><button class="use ${on ? 'done' : ''}" data-act="pickdraft" data-v="${esc(o.id)}">${on ? `${ic('check', 's')} Picked` : 'Pick'}</button></div>`;
  }).join('') || `<div class="none">No draft matches “${esc(rf.q)}”</div>`}</div>`;
      }
      body = `<div class="shb"><div class="mstep warn"><span class="n">1</span>Replace ${qt(name)}</div>
        <div class="rfwhy"><b>${qt(name)}</b> is ready — it may already be a card on your phone, so it is never un-marked. Pick the draft that takes its place; this note's content comes back out as a new draft.</div>${rows}</div>`;
      const why = C ? '' : empty ? `Nothing to replace ${qt(name)} with — back to draft can't run.` : 'Pick a draft first.';
      foot = `<div class="shfoot col">${why ? `<div class="why">${why}</div>` : ''}<div class="fr"><button class="sec" data-act="close">Cancel</button><button class="pri" data-act="rpcommit" ${C ? '' : 'disabled'}>${C ? `Review the swap · ${esc(C.text)}` : 'Review the swap'}</button></div></div>`;
    }
    return sheetShell('Back to draft', 'Back to draft', body, foot);
  }
  async function runRp() {
    const sh = S.sheet;
    if (!sh || sh.busy || !sh.rf.draft) return;
    const C = sh.rf.draft; const st = storedOf(); const name = st.text || E.f.text;
    const e0 = E;
    sh.busy = true; sh.confirm = false; render();
    // stabbur-refurbishing-fixes D5: Back to draft is /move with no type.
    const [path, body] = sh.kind === 'move' || sh.kind === 'back'
      ? ['move', { ...(sh.kind === 'move' ? { type: sh.to } : {}), draft_id: C.id, values: payload(E.f, false) }]
      : ['replace', { draft_id: C.id }];
    const r = await alone([e0.id, C.id], () => api(`/api/notes/${e0.id}/${path}`, jsonReq('POST', body)), (x) => x.status === 200);
    if (E !== e0) return;
    sh.busy = false;
    if (r.status !== 200) { if (sh.kind === 'back') sh.confirm = true; render(); toast(errMsg(r, sh.kind === 'move' ? 'Move failed' : sh.kind === 'back' ? 'Back to draft failed' : 'Replace failed')); return; }
    const replaced = sh.kind === 'move' || sh.kind === 'back' ? r.body.replaced : r.body;
    S.sheet = null;
    if (E.ctx === 'triage') {
      T.queue[T.index] = replaced;
      dropFromQueue([C.id]);
    }
    if (sh.kind === 'back') {
      // refurbishing-fixes follow-up (operator): stay on the ready note, now
      // holding the picked draft's content under its own type; the old
      // content's new draft is one click away in the toast.
      rebase(replaced);
      E.sim = []; E.simLoaded = false;
      render();
      loadSimilar();
      toastAct(`“${name}” now holds “${C.text}” — the old content is a new draft`, 'Open draft', 'x-open', r.body.moved.id, 'open');
      return;
    }
    if (sh.kind === 'move') {
      // B5: the new draft opens; the toast names the type and the replacement.
      S.pendingToast = `Moved to ${sh.to} · ${st.type} replaced with “${C.text}”`;
      location.hash = `#/notes/${r.body.moved.id}`;
      return;
    }
    // C5: the same id, now holding the draft's content, still ready.
    rebase(replaced);
    E.sim = []; E.simLoaded = false;
    render();
    loadSimilar();
    toast(`“${name}” replaced with “${C.text}”`);
  }

  /* ----------------------------------------------- notes list + filters -- */
  // note-list-filters NL1: everything below renders the SAME filter set for
  // two contexts — 'n' (the Notes list, reading/writing N.F) and 'q' (the
  // queue editor, reading/writing S.sheet.qe.filters) — and both use the
  // flat, comma-joined shape settings_store.py's QUEUE_FILTER_KEYS already
  // defines, so a chip toggled here and a queue loaded from storage are the
  // same data.
  function activeChips() {
    const F = N.F; const out = [];
    if (F.status) out.push(['status', F.status, FDEF.status.o.find((o) => o[0] === F.status)[1].toLowerCase()]);
    if (F.source_lang) out.push(['source_lang', F.source_lang, `source ${F.source_lang}`]);
    ['type', 'pos', 'origin'].forEach((f) => {
      multiVals(F, f).forEach((v) => { const opt = FDEF[f].o.find((o) => o[0] === v); out.push([f, v, (opt ? opt[1] : v).toLowerCase()]); });
    });
    PRES_FIELDS.forEach(([k, l]) => {
      const key = `${k}_presence`; const state = F[key];
      if (state) out.push(['pres', key, `${state === 'has' ? 'Has' : 'Missing'} ${l === 'IPA' ? l : l.toLowerCase()}`]);
    });
    ['created', 'updated'].forEach((k) => {
      const lbl = dateRangeLabel(F, k);
      if (lbl) out.push([k, '', `${k === 'created' ? 'Created' : 'Updated'} ${lbl}`]);
    });
    return out;
  }
  function resolvedFilterParams(F) {
    const p = { ...F };
    ['created', 'updated'].forEach((k) => {
      delete p[`${k}_quick`];
      const r = resolveDateRange(F, k);
      if (r.from) p[`${k}_from`] = r.from; else delete p[`${k}_from`];
      if (r.to) p[`${k}_to`] = r.to; else delete p[`${k}_to`];
    });
    return p;
  }
  function notesFilterParams() { return resolvedFilterParams(N.F); }
  // NL4/NL5: the effective sort sent to the server — a column the operator
  // explicitly picked wins; otherwise a search term means Best match and no
  // term means Updated, newest first (the same as before this change).
  function effectiveSort(ctx) {
    if (ctx === 'q') return S.sheet.qe.sort || 'updated_asc';
    if (N.sortExplicit) return N.sort;
    return (N.F.q || '').trim() ? 'best' : 'updated_desc';
  }
  function setSortFor(ctx, v) {
    if (v === '__best') {
      if (ctx === 'q') S.sheet.qe.sort = 'best'; else N.sortExplicit = false;
      return;
    }
    if (ctx === 'q') {
      const qe = S.sheet.qe;
      const curCol = (qe.sort || '').replace(/_(asc|desc)$/, ''); const curDir = (qe.sort || '').endsWith('_asc') ? 'asc' : 'desc';
      const showing = qe.sort !== 'best' && curCol === v;
      qe.sort = showing ? `${v}_${curDir === 'asc' ? 'desc' : 'asc'}` : `${v}_${SORT_DESC_FIRST.has(v) ? 'desc' : 'asc'}`;
      return;
    }
    const curCol = N.sort.replace(/_(asc|desc)$/, '');
    const showing = N.sortExplicit && curCol === v;
    N.sort = showing ? (N.sort.endsWith('_asc') ? `${v}_desc` : `${v}_asc`) : `${v}_${SORT_DESC_FIRST.has(v) ? 'desc' : 'asc'}`;
    N.sortExplicit = true;
  }
  let notesTimer;
  function fetchNotesSoon() { clearTimeout(notesTimer); notesTimer = setTimeout(fetchNotes, 250); }
  async function fetchNotes() {
    const seq = ++N.seq;
    N.loading = true;
    scheduleRender();
    const r = await api(`/api/notes/authoring${qs({ ...notesFilterParams(), sort: effectiveSort('n'), limit: notesRowsPerPage(), offset: N.offset })}`);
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
  // ---- the shared filter component (NL1): sections rendered flat, in the
  // design's fixed order, read/written through `ctx` ('n' or 'q').
  const fcBtn = (ctx, act, k, v, on, label, cls) => `<button class="${cls || 'fc'}" data-act="${act}" data-ctx="${ctx}" data-k="${esc(k)}" data-v="${esc(v)}" aria-pressed="${on}">${label}</button>`;
  const filterSec = (label, html) => `<div class="fsec"><span class="lb">${label}</span>${html}</div>`;
  // NA5: a row the search found only through an alternative spelling shows
  // that spelling muted beside its text (mockups/spelling-variants.html
  // "Search"), the matched part marked.
  function varHit(n) {
    const q = (N.F.q || '').trim().toLowerCase();
    if (!q || n.type !== 'word' || !activeScopes(N.F).includes('text') || !(n.variants || []).length) return '';
    if ([n.text, n.headword].some((x) => String(x || '').toLowerCase().includes(q))) return '';
    const v = n.variants.find((x) => [x.headword, ...Object.values(x.inflections || {})].some((y) => String(y || '').toLowerCase().includes(q)));
    if (!v) return '';
    const hw = String(v.headword || ''); const i = hw.toLowerCase().indexOf(q);
    const shown = i < 0 ? esc(hw) : `${esc(hw.slice(0, i))}<mark>${esc(hw.slice(i, i + q.length))}</mark>${esc(hw.slice(i + q.length))}`;
    return `<span class="nvar">${shown}</span>`;
  }
  function singleChipsHtml(ctx, F, key, opts) {
    const cur = F[key] || 'any';
    return `<div class="chips">${opts.map(([v, l]) => fcBtn(ctx, 'fst', key, v, cur === v, esc(l))).join('')}</div>`;
  }
  function multiChipsHtml(ctx, F, key, opts) {
    const cur = multiVals(F, key);
    return `<div class="chips">${opts.map(([v, l]) => fcBtn(ctx, 'fmt', key, v, cur.includes(v), esc(l))).join('')}</div>`;
  }
  function presGridHtml(ctx, F) {
    return `<div class="pres">${PRES_FIELDS.map(([k, l]) => {
      const key = `${k}_presence`; const cur = F[key] || 'any';
      return `<span class="k">${l}</span><div class="seg xs">${[['any', 'Any'], ['has', 'Has'], ['missing', 'Missing']].map(([v, t]) => `<button class="${v === 'any' ? 'any' : ''}" data-act="pr" data-ctx="${ctx}" data-k="${key}" data-v="${v}" aria-pressed="${cur === v}">${t}</button>`).join('')}</div>`;
    }).join('')}</div>`;
  }
  function dateBlockHtml(ctx, F, k) {
    const from = F[`${k}_from`] || ''; const to = F[`${k}_to`] || ''; const quick = F[`${k}_quick`] || '';
    const today = new Date().toISOString().slice(0, 10);
    return `<div class="drng"><input class="in" type="date" data-in="from" data-ctx="${ctx}" data-k="${k}" value="${esc(from)}" max="${today}" aria-label="${k === 'created' ? 'Created' : 'Updated'} from"><span>–</span><input class="in" type="date" data-in="to" data-ctx="${ctx}" data-k="${k}" value="${esc(to)}" max="${today}" aria-label="${k === 'created' ? 'Created' : 'Updated'} to"></div><div class="chips">${DATE_QUICK.map(([v, l]) => fcBtn(ctx, 'dq', k, v, quick === v, l)).join('')}</div>`;
  }
  function scopeChipsHtml(ctx, F, cls) {
    const active = activeScopes(F);
    return SEARCH_SCOPES.map(([k, l]) => fcBtn(ctx, 'sc', 'scope', k, active.includes(k), l, cls || 'fc sm')).join('');
  }
  function sortChipsHtml(ctx) {
    const F = ctxF(ctx); const hasQ = !!(F.q || '').trim();
    const val = effectiveSort(ctx);
    const isBest = val === 'best';
    const curCol = val.replace(/_(asc|desc)$/, ''); const curDir = val.endsWith('_asc') ? 'asc' : 'desc';
    const arrow = (dir) => `<span class="ar">${dir === 'asc' ? '▲' : '▼'}</span>`;
    return `<div class="chips">${hasQ ? fcBtn(ctx, 'so', '', '__best', isBest, 'Best match') : ''}${SORT_COLS.map(([k, l]) => {
      const on = !isBest && curCol === k;
      return fcBtn(ctx, 'so', '', k, on, `${l}${on ? arrow(curDir) : ''}`);
    }).join('')}</div>`;
  }
  function filterBody(ctx) {
    const F = ctxF(ctx);
    return `${filterSec('Search', `<input class="in" data-f="${ctx === 'q' ? 'qq' : 'search'}" id="q-${ctx}" value="${esc(F.q || '')}" aria-label="Search" placeholder="Search text, senses, examples, translations"><div class="chips">${scopeChipsHtml(ctx, F)}</div>`)}
      ${filterSec('Status', singleChipsHtml(ctx, F, 'status', FDEF.status.o))}
      ${filterSec('Type', multiChipsHtml(ctx, F, 'type', FDEF.type.o))}
      ${filterSec('Part of speech', multiChipsHtml(ctx, F, 'pos', FDEF.pos.o))}
      ${filterSec('Origin', multiChipsHtml(ctx, F, 'origin', FDEF.origin.o))}
      ${filterSec('Source language', singleChipsHtml(ctx, F, 'source_lang', FDEF.source_lang.o))}
      ${filterSec('Has / missing', presGridHtml(ctx, F))}
      ${filterSec('Created', dateBlockHtml(ctx, F, 'created'))}
      ${filterSec('Updated', dateBlockHtml(ctx, F, 'updated'))}
      ${filterSec('Sort by', sortChipsHtml(ctx))}`;
  }
  function filterSheet() {
    const n = N.total;
    const inner = `<div class="shb">${filterBody('n')}</div>`;
    return sheetShell('Filters', 'Filters', inner, `<div class="shfoot"><button class="sec" data-act="freset">Reset</button><button class="pri" data-act="close">${N.loading ? 'Counting…' : `Show ${n} note${n === 1 ? '' : 's'}`}</button></div>`);
  }
  function notesPage() {
    const d = S.vp === 'desktop'; const L = N.rows; const A = activeChips();
    const hasQ = !!(N.F.q || '').trim();
    const limit = notesRowsPerPage();
    const chips = A.length ? `<div class="achips">${A.map(([f, v, l]) => `<button class="ac" data-act="rm" data-k="${f}" data-v="${v}" aria-label="Remove filter ${esc(l)}">${esc(l)} ${ic('x')}</button>`).join('')}<button class="clr" data-act="freset">Clear all</button></div>` : '';
    const sub = (n) => [n.type, n.pos, glossOf(n), rel(n.updated_at)].filter(Boolean).map(esc).join(' · ');
    const isBest = effectiveSort('n') === 'best';
    const curCol = N.sort.replace(/_(asc|desc)$/, ''); const curDir = N.sort.endsWith('_asc') ? 'asc' : 'desc';
    const arrow = (dir) => `<span class="ar">${dir === 'asc' ? '▲' : '▼'}</span>`;
    let rows;
    if (N.error) rows = `<div class="nores">${esc(N.error)}</div>`;
    else if (!L.length) rows = `<div class="nores">${N.loading ? 'Loading…' : (N.total ? 'No notes on this page — the filters changed under it.' : 'No notes match these filters.')}</div>`;
    else if (d) {
      // NL6: nine sortable columns, no Complete column; the table is
      // `table-layout:fixed` (ui.css) so a long translation (or text) is
      // the only thing that ever grows — cut with `…`, full value in the
      // title tooltip (NL6's acceptance 4).
      rows = `<div class="tblw"><table class="tbl"><thead><tr>${SORT_COLS.map(([k, l]) => {
        const on = !isBest && curCol === k;
        return `<th class="srt${on ? ' on' : ''}" data-act="hs" data-v="${k}">${l}${on ? arrow(curDir) : ''}</th>`;
      }).join('')}</tr></thead><tbody>
      ${L.map((n) => { const gl = glossOf(n); return `<tr data-act="open" data-v="${esc(n.id)}" tabindex="0"><td class="trc" title="${esc(n.text)}">${esc(n.text)}${varHit(n)}</td><td>${esc(n.type)}</td><td>${n.pos ? esc(n.pos) : '<span style="color:var(--faint)">—</span>'}</td><td class="trc" title="${esc(gl)}">${esc(gl)}</td><td>${esc(n.origin)}</td><td><span class="st ${n.status}">${n.status}</span></td><td style="color:var(--faint)">${n.audio_blob ? ic('snd', 's') : '—'}</td><td class="num">${esc(rel(n.created_at))}</td><td class="num">${esc(rel(n.updated_at))}</td></tr>`; }).join('')}</tbody></table></div>`;
    } else {
      rows = `<div class="nlist">${L.map((n) => `<button class="nrow" data-act="open" data-v="${esc(n.id)}"><div class="ntop"><span class="nhw">${esc(n.text)}${varHit(n)}</span><span class="ngl"><span class="${n.audio_blob ? '' : 'off'}" title="${n.audio_blob ? 'has audio' : 'no audio'}">${ic('snd')}</span><span class="sdot ${n.status}" title="${n.status}"></span></span></div><div class="nsub">${sub(n)}</div></button>`).join('')}</div>`;
    }
    const presCount = PRES_FIELDS.filter(([k]) => N.F[`${k}_presence`]).length;
    const fb = d ? `<div class="fbar">${[
      pickBtn('f:status', `Status${N.F.status ? ` <b>${FDEF.status.o.find((o) => o[0] === N.F.status)[1]}</b>` : ''} ${ic('caret')}`, `fbx${N.F.status ? ' on' : ''}`),
      pickBtn('f:type', `Type${multiVals(N.F, 'type').length ? ` <b>${multiVals(N.F, 'type').length}</b>` : ''} ${ic('caret')}`, `fbx${multiVals(N.F, 'type').length ? ' on' : ''}`),
      pickBtn('f:pos', `Part of speech${multiVals(N.F, 'pos').length ? ` <b>${multiVals(N.F, 'pos').length}</b>` : ''} ${ic('caret')}`, `fbx${multiVals(N.F, 'pos').length ? ' on' : ''}`),
      pickBtn('f:origin', `Origin${multiVals(N.F, 'origin').length ? ` <b>${multiVals(N.F, 'origin').length}</b>` : ''} ${ic('caret')}`, `fbx${multiVals(N.F, 'origin').length ? ' on' : ''}`),
      pickBtn('f:source_lang', `Source language${N.F.source_lang ? ` <b>${N.F.source_lang}</b>` : ''} ${ic('caret')}`, `fbx${N.F.source_lang ? ' on' : ''}`),
      pickBtn('f:pres', `Has / missing${presCount ? ` <b>${presCount}</b>` : ''} ${ic('caret')}`, `fbx${presCount ? ' on' : ''}`),
      pickBtn('f:created', `Created${dateRangeLabel(N.F, 'created') ? ' <b>1</b>' : ''} ${ic('caret')}`, `fbx${dateRangeLabel(N.F, 'created') ? ' on' : ''}`),
      pickBtn('f:updated', `Updated${dateRangeLabel(N.F, 'updated') ? ' <b>1</b>' : ''} ${ic('caret')}`, `fbx${dateRangeLabel(N.F, 'updated') ? ' on' : ''}`),
    ].join('')}</div>` : '';
    const scp = hasQ ? `<div class="scp">${scopeChipsHtml('n', N.F)}</div>` : '';
    const from = N.total ? N.offset + 1 : 0; const to = Math.min(N.offset + limit, N.total);
    const page = Math.floor(N.offset / limit) + 1; const pages = Math.max(1, Math.ceil(N.total / limit));
    // NL7: « ‹ up to 3 pages either side › » then the shown range, plus a
    // Rows-per-page picker (reuses the pickDef('rows') list below).
    const pb = (p, label, dis, cur) => `<button data-act="pg" data-v="${p}" ${dis ? 'disabled' : ''} ${cur ? 'class="cur" aria-current="page"' : ''} aria-label="${typeof label === 'number' ? `Page ${label}` : esc(label)}">${label}</button>`;
    const nums = []; for (let p = Math.max(1, page - 3); p <= Math.min(pages, page + 3); p += 1) nums.push(pb(p, p, false, p === page));
    const pager = `<div class="pager">${pb(1, '«', page === 1)}${pb(Math.max(1, page - 1), '‹', page === 1)}${nums.join('')}${pb(Math.min(pages, page + 1), '›', page === pages)}${pb(pages, '»', page === pages)}${pickBtn('rows', `Rows ${limit} ${ic('caret', 's')}`, 'sortb')}<span>${from}–${to} of ${N.total}</span></div>`;
    const sortL = isBest ? 'Best match' : `${(SORT_COLS.find((c) => c[0] === curCol) || [curCol, curCol])[1]} ${curDir === 'asc' ? '▲' : '▼'}`;
    return `<div class="wrap"><div class="ph"><h1>Notes</h1><span class="n">${N.total}${N.all !== null ? ` of ${N.all}` : ''}</span><span class="sp"></span>
      ${d ? '<button class="btn-s" data-act="triage-these">Triage these</button>' : ''}<a class="btn-p" href="#/new-note">${ic('plus')} New note</a></div>
      <div class="srch"><label class="box">${ic('search')}<input class="in" id="srch" data-f="search" placeholder="Search text, senses, examples, translations" value="${esc(N.F.q || '')}"></label>
        ${d ? scp : `<button class="fbtn" data-act="fsheet">${ic('filter')} Filters ${A.length ? `<b>${A.length}</b>` : ''}</button>`}</div>
      ${d ? '' : scp}
      ${fb}${chips}
      ${d ? '' : `<div class="lmeta"><span>${N.total} note${N.total === 1 ? '' : 's'}</span><span class="sp"></span>${pickBtn('sort', `${ic('sort')} ${esc(sortL)} ${ic('caret')}`, 'sortb')}</div>`}
      ${rows}
      ${!d && (A.length || hasQ) ? `<div style="padding-top:12px"><button class="btn-s" data-act="triage-these">Triage these ${N.total}</button></div>` : ''}
      ${pager}</div>`;
  }

  /* ---------------------------------------------------------- settings -- */
  // stabbur-senses-model SM15 (gate mockup "Settings → Prefill", 1-1).
  const PF_CTX = [['triage', 'Triage'], ['editor', 'Note editor']];
  const PF_KINDS = [['definitions', 'Definitions'], ['ipa', 'IPA'], ['audio', 'Audio'], ['expressions', 'Expressions']];
  function prefillSection(s) {
    const pf = s.prefill || {};
    const on = pf.on_open || {}; const ac = pf.auto_continue || {}; const st = pf.stages || {};
    const nt = pf.next_tab_after_continue || {};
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
      <div class="si"><div class="t">Next tab after Continue<small>phone only: Continue moves to the Sound tab</small></div><div class="ctl">${PF_CTX.map(([c, l]) => `<span class="tgl">${l}${tg('pf-tab', c, nt[c] !== false, `Next tab after Continue in ${l}`)}</span>`).join('')}</div></div>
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
  // SM30 (sound mockup "Settings → IPA / Audio", 1-1) and SM36
  // (expressions mockup "Settings → Expressions", 1-1). Every list is a
  // drag-ordered `.plist` with on/off; the two dialect lists are separate.
  function plistHtml(kind, order, disabled) {
    if (!order.length) return '<div class="nopara">No providers — smia did not list any for this kind.</div>';
    return `<ul class="plist" data-kind="${esc(kind)}">${order.map((p, i) => { const off = disabled.includes(p); return `<li data-p="${esc(p)}" class="${off ? 'off' : ''}"><span class="h" tabindex="0" role="button" aria-label="Move ${esc(p)}">${ic('drag')}</span><span class="o">${i + 1}</span><span class="nm">${esc(p)}</span><button class="tg" data-act="poff" data-k="${esc(kind)}" data-v="${esc(p)}" aria-pressed="${!off}" aria-label="${esc(p)} on"></button></li>`; }).join('')}</ul>`;
  }
  const provInfo = (s, k) => ((s.providers || {})[k]) || { order: [], disabled: [] };
  const pickCls = (id) => (S.setPick === id ? 'pick' : '');
  function ipaSection(s) {
    const d = dialectList('ipa'); const pv = provInfo(s, 'ipa');
    return `<section class="sg2 ${pickCls('ipa')}" id="set-ipa"><h2>IPA ${saveStatusSpan('ipa')}</h2>
      <div class="slb">Dialects</div>${plistHtml('dia:ipa', d.order, d.disabled)}<div class="slb">Providers</div>${plistHtml('ipa', pv.order, pv.disabled || [])}</section>`;
  }
  function audioSection(s) {
    const d = dialectList('audio'); const pv = provInfo(s, 'tts'); const lk = provInfo(s, 'links');
    return `<section class="sg2 ${pickCls('audio')}" id="set-audio"><h2>Audio ${saveStatusSpan('audio')}</h2>
      <div class="slb">Dialects</div>${plistHtml('dia:audio', d.order, d.disabled)}<div class="slb">Providers</div>${plistHtml('tts', pv.order.filter((p) => !LINKP.includes(p)), pv.disabled || [])}<div class="slb">Links</div>${plistHtml('links', lk.order, lk.disabled || [])}</section>`;
  }
  function expressionsSection(s) {
    const pv = provInfo(s, 'expressions'); const g = (s.expressions || {}).grouping === 'expression' ? 'expression' : 'provider';
    return `<section class="sg2" id="set-expressions"><h2>Expressions ${saveStatusSpan('expressions')}</h2>
      ${plistHtml('expressions', pv.order, pv.disabled || [])}
      <div class="si"><span class="t">Group by</span><div class="seg" role="group" aria-label="Group by">${[['provider', 'Provider'], ['expression', 'Expression']].map(([k, l]) => `<button data-act="x-sgrp" data-v="${k}" aria-pressed="${g === k}">${l}</button>`).join('')}</div></div></section>`;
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
    return `<div class="wrap"><div class="ph"><h1>Settings</h1><span class="sp"></span>${saveStatusSpan('providers')}<button class="btn-s" data-act="prov-refresh">${ic('redo')} Refresh providers</button></div><div class="sets">
      <section class="sg2"><h2>Appearance ${saveStatusSpan('appearance')}</h2>
        <div class="si"><div class="t">Theme<small>Auto follows the device</small></div>${seg('theme', [['auto', 'Auto'], ['light', 'Light'], ['dark', 'Dark']])}</div>
        <div class="si"><div class="t">Value colour<small>the colour of everything you type</small></div><div class="swr">${[['blue', '#0b5cff'], ['teal', '#00897b'], ['violet', '#7c3aed'], ['orange', '#d9480f']].map(([k, c]) => `<button class="sw" data-act="set" data-k="value_color" data-v="${k}" aria-pressed="${s.value_color === k}" aria-label="${k}" title="${k}" style="--c:${c}"></button>`).join('')}<label class="sw swc" title="Custom" aria-pressed="${s.value_color === 'custom'}" style="--c:${esc(custom)}"><input type="color" id="s_valc" data-f="valc" value="${esc(custom)}" aria-label="Custom value colour"></label></div></div>
        <div class="si"><div class="t" style="flex:1 1 100%"><small>Preview</small><span style="color:var(--val);font-size:16px">komme i vei · get going</span></div></div></section>
      ${prefillSection(s)}
      <section class="sg2"><h2>Triage ${saveStatusSpan('triage')}</h2>
        <div class="si"><div class="t">Leaving a note<small>Saves as you edit and when you leave</small></div>${seg('triage_navigate_save', [['autosave', 'Autosave'], ['manual', 'Manual']])}</div></section>
      ${definitionsSection(s)}
      ${ipaSection(s)}
      ${audioSection(s)}
      ${expressionsSection(s)}
      <section class="sg2"><h2>Provider order</h2><p class="hint">Drag to reorder. The first enabled provider prefills; suggestion sheets list them in this order.</p>
        ${settingsKinds().map(([k, label]) => {
    const info = providers[k] || { order: [], disabled: [] };
    return `<div class="pk"><div class="kh">${label}${saveStatusSpan(k)}</div>
          ${info.order.length ? `<ul class="plist" data-kind="${k}">${info.order.map((p, i) => { const off = (info.disabled || []).includes(p); return `<li data-p="${esc(p)}" class="${off ? 'off' : ''}"><span class="h" tabindex="0" role="button" aria-label="Move ${esc(p)}">${ic('drag')}</span><span class="o">${i + 1}</span><span class="nm">${esc(p)}</span><button class="tg" data-act="poff" data-k="${k}" data-v="${esc(p)}" aria-pressed="${!off}" aria-label="Enable ${esc(p)}"></button></li>`; }).join('')}</ul>` : '<div class="nopara">No providers — smia did not list any for this kind.</div>'}</div>`;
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
  function openQueueEditor(asNew) {
    const q = activeQueue();
    const isNew = asNew || !q || q.builtin || q.adhoc;
    S.sheet = {
      kind: 'queue', anim: true,
      qe: { id: q && !isNew ? q.id : null, isNew, builtin: !!(q && q.builtin), name: q && !q.builtin ? (q.name || '') : '', filters: { ...((q && q.filters) || {}) }, sort: (q && q.sort) || 'updated_asc' },
    };
  }
  // note-list-filters NL1/spec `note-triage`: the SAME sections, in the SAME
  // order, as the Notes list's filter sheet (filterBody('q') below) — only
  // a Name field is added at the top, and Delete/Save replace Reset/Show N.
  function queueSheet() {
    const qe = S.sheet.qe;
    const inner = `<div class="shb">
      ${filterSec('Name', `<input class="in qname" data-f="qname" value="${esc(qe.name)}" placeholder="Name this queue" aria-label="Queue name">`)}
      ${filterBody('q')}
      <div class="shf">${qe.isNew ? (activeQueue() && activeQueue().builtin ? 'A built-in queue cannot be edited — this saves a new queue.' : 'Saved as a new queue.') : 'The order is stored with the queue, not globally.'}</div></div>`;
    const foot = `<div class="shfoot">${qe.isNew ? '<button class="sec" data-act="close">Cancel</button>' : '<button class="sec" data-act="qdel" style="color:var(--danger)">Delete queue</button>'}<button class="pri" data-act="qsave">${qe.isNew ? 'Save as new queue' : 'Save queue'}</button></div>`;
    return sheetShell('Queue', qe.isNew ? 'New queue' : 'Edit queue', inner, foot);
  }

  /* ------------------------------------------------------- main render -- */
  const editorCtx = () => (['triage', 'note', 'new'].includes(S.page) ? S.page : null);
  function captureFocus() {
    const el = document.activeElement;
    // The Related layer keeps its own focus: render() never touches it.
    if (el && xLayer.contains(el)) return null;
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
  function focusPed(k) { const el = app.querySelector(`[data-ped="${CSS.escape(k)}"]`); if (el) { el.focus(); placeCaret(el, null); } }
  // SR3: a pill's inline edit. Enter saves, Esc cancels, "," saves and opens
  // the next pill; emptying a pill deletes it. One undo step per commit —
  // the no-op paths (empty "new" pill, unchanged text) take none.
  let pedChain = false; let pedCancel = false;
  // The storing half of a commit, no rendering: what the form changed by, or
  // null for nothing.
  function storePed(key, raw) {
    const [c, l, iv] = key.split(':'); const s = sCard(c);
    const t = raw.replace(/\s+/g, ' ').trim();
    if (!s) return null;
    if (iv === 'new') {
      // SR1: an equal pill already there adds nothing — not even an undo
      // step.
      if (!t || (s.definition[l] || []).some((p) => pillKey(p) === pillKey(t))) return null;
      sSnap();
      (s.definition[l] || (s.definition[l] = [])).push(t);
      return 'added';
    }
    const i = +iv; const arr = s.definition[l]; const old = arr && arr[i];
    if (old == null || t === old) return null;
    sSnap();
    if (!t) { arr.splice(i, 1); if (!arr.length) delete s.definition[l]; return 'deleted'; }
    const dupAt = arr.findIndex((p, j) => j !== i && pillKey(p) === pillKey(t));
    if (dupAt >= 0) arr.splice(i, 1); else arr[i] = t;
    return 'changed';
  }
  function commitPed(el) {
    const [c, l, iv] = el.dataset.ped.split(':');
    const chained = pedChain; pedChain = false;
    const fold = E.sx.edit && E.sx.edit.fold;
    E.sx.edit = null;
    const s = sCard(c);
    if (!s || (iv !== 'new' && (s.definition[l] || [])[+iv] == null)) { render(); return; }
    const did = storePed(el.dataset.ped, el.textContent);
    if (did) {
      if (fold) E.sx.undo.pop(); // the fold already took this edit's undo step
      if (did === 'deleted') toastUndo('Deleted');
      afterEdit();
    }
    if (chained && (iv !== 'new' || el.textContent.trim())) E.sx.edit = { c, l, i: 'new' };
    render(); if (E.sx.edit) focusPed(`${c}:${l}:new`);
  }
  // note-autosave-and-sense-layout D4: a pill's text reaches the form only
  // on blur, which leaving by Back never gives it. With `stay` the page is
  // only hidden: the pill stays open as an edit of what was just stored, and
  // a text that is empty or equals another pill waits for the real commit.
  function foldPed(stay) {
    const el = mainEl.querySelector('[data-ped]'); const ed = E.sx.edit;
    if (!el || !ed) return;
    const key = el.dataset.ped; const [c, l, iv] = key.split(':'); const s = sCard(c);
    if (!stay) {
      if (storePed(key, el.textContent)) E.armed = true;
      E.sx.edit = null;
      return;
    }
    const k = pillKey(el.textContent.replace(/\s+/g, ' ').trim());
    if (!s || !k || (s.definition[l] || []).some((p, j) => String(j) !== iv && pillKey(p) === k)) return;
    const old = iv === 'new' ? null : (s.definition[l] || [])[+iv];
    if (!storePed(key, el.textContent)) return;
    if (ed.fold) E.sx.undo.pop(); else ed.fold = { old, undo: E.sx.undo.length };
    if (iv === 'new') { ed.i = s.definition[l].length - 1; el.dataset.ped = `${c}:${l}:${ed.i}`; }
    afterEdit();
  }
  // Esc after such a fold still means "as it was before I started".
  function unfoldPed() {
    const { c, l, i, fold } = E.sx.edit; const s = sCard(c); const arr = s && s.definition[l];
    if (!arr) return;
    if (fold.old == null) { arr.splice(i, 1); if (!arr.length) delete s.definition[l]; } else arr[i] = fold.old;
    if (E.sx.undo.length === fold.undo) E.sx.undo.pop();
    afterEdit();
  }
  let renderQueued = false;
  function scheduleRender() {
    // Never under a senses drag: re-rendering would drop the drag source.
    if (SDR) { SDR.pend = true; return; }
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(() => { renderQueued = false; render(); });
  }
  function render(opts = {}) {
    if (sSweep()) setTimeout(() => { if (E) afterEdit(true); }, 0);
    autoWatch();
    document.documentElement.classList.toggle('vp-phone', S.vp === 'phone');
    document.documentElement.classList.toggle('vp-desktop', S.vp === 'desktop');
    const sc = mainEl.querySelector('.scroll'); const st = (!opts.top && sc) ? sc.scrollTop : 0;
    const shb = mainEl.querySelector('.shb'); const shst = shb ? shb.scrollTop : 0;
    const fc = opts.top ? null : captureFocus();
    const ctx = editorCtx();
    const navAt = { triage: 'triage', note: 'notes', new: 'notes', notes: 'notes', dups: 'dups', settings: 'settings', grammar: 'grammar' }[S.page];
    const top = `<div class="wrap"><div class="top"><a class="wm" href="#/notes">stabbur<i>.</i></a><nav class="nav">${NAV.map(([k, l]) => `<a href="#/${k}" ${navAt === k ? 'aria-current="page"' : ''}>${l}</a>`).join('')}</nav></div></div>`;
    const main = ctx ? editorPage(ctx) : S.page === 'notes' ? notesPage() : S.page === 'dups' ? dupPage() : S.page === 'settings' ? settingsPage() : grammarPage();
    app.classList.toggle('docked', S.vp === 'desktop' && !!ctx && !!E && !!S.sheet && ['definitions', 'ipa', 'audio'].includes(S.sheet.kind));
    // NA1: a date-range bound being typed into inside a sheet (the phone
    // Filters sheet, the queue editor) must not be rebuilt either: the page
    // render waits until it loses focus (see the focusout handler), and the
    // sheet's own live bits are synced in place meanwhile.
    const dateEl = typingDate();
    if (dateEl && mainEl.contains(dateEl) && S.sheet) { dateHold = true; syncDateBits(); return; }
    mainEl.innerHTML = `<div class="scroll" id="scroll">${top}${main}</div>${ctx && E ? bar(ctx) : ''}${pop()}${sheet()}${sOverlay()}`;
    // The Created/Updated popover is never rebuilt while it stays open:
    // Chrome reports no focused element for an instant while a date field
    // auto-advances between its segments, so "is it focused" alone cannot
    // protect it. Its live bits are synced in place instead.
    const keepDates = S.pick && menuEl.dataset.k === S.pick.k && ['f:created', 'f:updated'].includes(S.pick.k) && menuEl.querySelector('input[type="date"]');
    if (keepDates || (dateEl && menuEl.contains(dateEl) && S.pick && menuEl.dataset.k === S.pick.k)) syncDateBits();
    else { menuEl.innerHTML = menuHtml(); menuEl.dataset.k = S.pick ? S.pick.k : ''; }
    if (toastEl.parentNode !== app) app.append(failEl, toastEl);
    mainEl.querySelector('.scroll').scrollTop = st;
    const nb = mainEl.querySelector('.shb');
    if (nb && S.sheet && !S.sheet.anim) nb.scrollTop = shst;
    if (S.sheet) S.sheet.anim = false; // the open animation runs once, on the first render only
    autosize(); bindDrag(); bindWave(); restoreFocus(fc);
    if (ctx && E) checkIdentical();
    ensureRefill();
    document.title = ctx && E ? `${E.f.text || 'New note'} — stabbur` : `${({ notes: 'Notes', dups: 'Duplicates', settings: 'Settings', grammar: 'Grammar', triage: 'Triage', note: 'Note', new: 'New note' })[S.page] || 'stabbur'} — stabbur`;
  }
  // NA1: the date input the operator is typing into, if any.
  let dateHold = false;
  function typingDate() {
    const el = document.activeElement;
    return el && el.tagName === 'INPUT' && el.type === 'date' && el.dataset && el.dataset.in ? el : null;
  }
  // What a skipped render would have changed around a focused date input:
  // the quick chips' pressed state, the Filters sheet's count button.
  function syncDateBits() {
    const ctxFilters = (ctx) => (ctx === 'q' ? (S.sheet && S.sheet.qe && S.sheet.qe.filters) : N.F);
    app.querySelectorAll('[data-act="dq"]').forEach((b) => {
      const F = ctxFilters(b.dataset.ctx);
      if (F) b.setAttribute('aria-pressed', String(F[`${b.dataset.k}_quick`] === b.dataset.v));
    });
    // A quick chip clears the typed bounds: an input not being typed into
    // shows what the filter holds.
    app.querySelectorAll('input[type="date"][data-in]').forEach((i) => {
      const F = ctxFilters(i.dataset.ctx);
      const v = (F && F[`${i.dataset.k}_${i.dataset.in}`]) || '';
      if (i !== document.activeElement && i.value !== v) i.value = v;
    });
    const cnt = mainEl.querySelector('.sheet [data-act="close"].pri');
    if (cnt && S.sheet && S.sheet.kind === 'filters') { const n = N.total; cnt.textContent = N.loading ? 'Counting…' : `Show ${n} note${n === 1 ? '' : 's'}`; }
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
    // note-triage: a changed part of speech reshapes the paradigm to a fresh
    // set of gaps, so the triage belt re-runs the inflections walk at once.
    if (E.ctx === 'triage' && v && v !== old && SHAPES[v]) prefillInflectionsOnly();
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
    keys.forEach((k) => { if (c.v[k] !== undefined) { E.f.inflections[k] = String(c.v[k]); filled += 1; } });
    return filled;
  }
  function setAudio(sha, from, provName) {
    E.f.audio_blob = sha;
    E.f.audio_sel_ms = null;
    E.audioFrom = from;
    loadWave(sha);
  }
  async function useCand(p, i) {
    const k = S.sheet.kind; const st = E.cands[k];
    const c = st && st.P[p] && st.P[p].list[i];
    if (!c) return;
    let msg = `Used from ${p}`;
    if (k === 'pos') { setPos(c.v); }
    // SM26: Use REPLACES — smia assembles a phrase's transcription itself.
    else if (k === 'ipa') { E.f.transcription = c.v; }
    else if (k === 'translations') { E.f.translations.push({ lang: c.lang, text: c.v }); msg = `Added ${c.lang.toUpperCase()} translation from ${p}`; }
    else if (k === 'inflections') { const n = applyParadigm(c); msg = n ? `${n} form${n === 1 ? '' : 's'} filled from ${p}` : `Nothing to apply from ${p}`; }
    else if (k === 'stt') {
      // `text` is the note's primary content: replacing a different text
      // asks once, in place (stt-text-suggest D5), never through a dialog.
      const key = `${p}:${i}`;
      if (E.f.text.trim() && E.f.text.trim() !== c.v && S.sheet.confirmStt !== key) { S.sheet.confirmStt = key; render(); return; }
      E.f.text = c.v;
    } else if (k === 'audio') {
      // SM28: Use on a row that has not loaded yet waits for its load
      // (a superset's own /tts first), then attaches.
      const e0 = E; const sh = S.sheet;
      sh.busy = audKey(c); render();
      const A = await audLoad(c);
      if (E !== e0) return;
      sh.busy = null;
      if (!A) { render(); return; }
      const r = await api('/api/enrich/tts/use', jsonReq('POST', { sha256: A.sha }));
      if (E !== e0) return;
      if (r.status !== 200 || !r.body || !r.body.sha256) { render(); toast(errMsg(r, 'Could not fetch that candidate’s audio')); return; }
      setAudio(r.body.sha256, p, p);
      E.usedSha = A.sha; E.usedBlob = r.body.sha256;
    }
    if (['pos', 'inflections', 'stt'].includes(k)) S.sheet = null;
    E.armed = true;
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
  // Every step takes `force`: the gap-filling Prefill passes it falsy and
  // keeps its "already has a value" guards; Force prefill passes it true,
  // which skips exactly those guards and nothing else (design D7).
  const PREFILL_STEPS = {
    async pos(force) {
      if ((E.f.pos && !force) || !defaultQuery('pos')) return false;
      const hit = await walkKind('pos', force, (P) => P.list.map((c) => c.v).find(Boolean) || null);
      if (!hit) return false;
      setPos(hit.v, true);
      return true;
    },
    // SM29: dialect-major — the IPA dialect list, then providers, the first
    // candidate that is not partial. It needs every enabled provider's
    // answer, since a lower provider's standard row outranks a higher
    // provider's east one.
    async ipa(force) {
      if ((E.f.transcription.trim() && !force) || !defaultQuery('ipa')) return false;
      const st = kindState('ipa', force);
      await Promise.all(enabledFor('ipa').map((p) => st.W && st.W[p]));
      if (!E || E.cands.ipa !== st) return false;
      const hit = ipaPick(st);
      if (!hit || (E.f.transcription.trim() && !force)) return false;
      E.f.transcription = hit.c.v;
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
          const c = (P.list || []).find((x) => x.lang === lang);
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
        any = true;
      });
      return any;
    },
    async inflections(force) {
      if (!SHAPES[E.f.pos] || !defaultQuery('inflections')) return false;
      const hit = await walkKind('inflections', force, (P) => (P.list[0] && P.list[0].v ? P.list[0] : null));
      const c = hit && hit.v;
      if (!c || !c.v) return false;
      let any = false;
      // Gate off, no headword yet: the lookup ran on the text as written and
      // the headword is smia's first candidate's, exactly as it spelled it.
      if (!E.f.headword.trim() && typeHas('headword') && c.headword) { E.f.headword = String(c.headword).trim(); any = true; }
      shapeKeys(E.f.pos).forEach((k) => {
        if ((force || !hasText(E.f.inflections[k])) && c.v[k]) { E.f.inflections[k] = String(c.v[k]); any = true; }
      });
      if (any) E.shapeSeen = E.f.pos;
      return any;
    },
    // SM29: the audio dialect list (Unassigned at its configured place),
    // then providers, the first EXACT recording — never a superset, and
    // never by the sheet's render order.
    async audio(force) {
      if ((E.f.audio_blob && !force) || !defaultQuery('audio')) return false;
      const st = kindState('audio', force);
      await Promise.all(enabledFor('audio').map((p) => st.W && st.W[p]));
      if (!E || E.cands.audio !== st) return false;
      const hit = audioPick(st);
      const c = hit && hit.c;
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
  // senses-editor-rehaul SR8 (replaces SM25's "leave alone unless Force"):
  // Senses Prefill ADDS, folding duplicates. The base provider/caps are
  // unchanged (SM25); each incoming sense sharing at least one equal pill
  // with an existing sense merges into it (SR7's union merge); every other
  // incoming sense is appended. Running Prefill twice adds nothing, because
  // by then every incoming sense shares a pill with what is already there.
  // Force behaves the same as a normal Prefill for senses specifically.
  PREFILL_STEPS.senses = async (force) => {
    if (!defaultQuery('definitions')) return false;
    const d = settings().definitions || {};
    const N = Number.isInteger(d.prefill_senses) ? d.prefill_senses : 3;
    const M = Number.isInteger(d.prefill_examples) ? d.prefill_examples : 2;
    const hit = await walkKind('definitions', force, (P) => {
      const cd = (P.cands || [])[0];
      if (!cd) return null;
      const items = cd.senses.map(keptSug).filter(sugHasDef).slice(0, N);
      return items.length ? items : null;
    });
    if (!hit) return false;
    let any = false;
    hit.v.forEach((x) => {
      const incoming = { ...x, examples: x.examples.slice(0, M) };
      const match = E.f.senses.find((c) => defLangs(incoming.def).some((l) => hasL(incoming.def, l)
        && (c.definition[l] || []).some((p) => incoming.def[l].some((ip) => pillKey(ip) === pillKey(p)))));
      if (match) { mergeInto(match, incoming); E.sx.used[x.id] = match._id; }
      else { const c = newSense(incoming); E.sx.used[x.id] = c._id; }
      any = true;
    });
    return any;
  };
  // SM34: a Prefill fetches the expressions for the Related pill's COUNT
  // only — it fills no field (the drawer is where they are used).
  PREFILL_STEPS.expressions = async (force) => {
    if (!defaultQuery('expressions')) return false;
    loadIdKeys();
    const st = kindState('expressions', force);
    await Promise.all(enabledFor('expressions').map((p) => st.W && st.W[p]));
    return false;
  };
  // Which field-filling step serves which lookup kind.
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
  const formParadigm = (pos) => Object.fromEntries(shapeKeys(pos).map((k) => [k, E.f.inflections[k] || '']));
  async function openGate(force, onOpen) {
    const pf = settings().prefill || {};
    const ctx = gateCtx();
    // SM15: the countdown runs only where that context's Prefill on open
    // is on, and only for the Prefill that ran on open.
    const secs = onOpen && (pf.on_open || {})[ctx] && ((pf.auto_continue || {})[ctx] || 0) > 0 ? pf.auto_continue[ctx] : 0;
    const text = E.f.text.trim();
    // SM12: a stored headword + part of speech is the Used row.
    const stored = E.f.headword.trim() && E.f.pos ? { hw: E.f.headword.trim(), pos: E.f.pos, par: formParadigm(E.f.pos) } : null;
    E.gate = { open: true, force, loading: true, query: text, cands: stored ? [{ ...stored, note: true }] : [], sel: stored ? 0 : -1, mode: 'pick', edit: null, menu: false, run: secs > 0, left: secs, delay: secs, error: null };
    S.tab = 'word';
    clearInterval(gateTick);
    if (secs) gateTick = setInterval(tickGate, 1000);
    await gateLookup(text, force);
  }
  // The note's own agreed reading — the `note` box's Used row. Always rebuilt
  // from the note, never from an answer, so a re-run cannot remove it.
  const gateStored = () => (E.f.headword.trim() && E.f.pos ? { hw: E.f.headword.trim(), pos: E.f.pos, par: formParadigm(E.f.pos) } : null);
  // The gate's Stage-1 work: `/inflections` across the enabled providers plus
  // every kind moved to Stage 1 (SM13), all for `text`. Run on open and by the
  // footer's re-run (stabbur-refurbishing-fixes D1).
  async function gateLookup(text, force, fresh) {
    const e0 = E;
    const stored = gateStored();
    E.s1q = {};
    const s1 = STAGE_KINDS.filter((k) => stageOf(k) === 1 && PREFILL_STEPS[STAGE_STEP[k]] && kindApplies(k));
    s1.forEach((k) => { E.s1q[k] = text; });
    E.prefilling = true;
    E.stage1 = runSteps(s1.map((k) => STAGE_STEP[k]), force);
    render();
    const lang = smiaLang(E.f.source_lang);
    const provs = kindProviders('inflections').enabled;
    // A re-run re-sends the lookup rather than answer from the client cache.
    if (fresh) provs.forEach((p) => lookupCache.delete(JSON.stringify(['inflections', p, { query: text, lang }])));
    const answers = await Promise.all(provs.map((p) => enrich('inflections', p, { query: text, lang }, force).then((r) => [p, r])));
    if (E !== e0 || !E.gate || !E.gate.open) return;
    const G = E.gate;
    G.query = text;
    // ONE smia box: every enabled provider's candidates in provider order,
    // a reading another provider already gave dropped.
    const seen = new Map(); const cands = []; const errs = [];
    answers.forEach(([p, r]) => {
      if (r.status !== 200 || !r.body || !Array.isArray(r.body.candidates)) { errs.push(`${p}: ${errMsg(r, 'Lookup failed')}`); return; }
      r.body.candidates.forEach((c) => {
        const pos = canonicalPos(c.pos) || c.pos || '';
        const hw = String(c.headword || '').trim();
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
    if (G.left <= 0) { clearInterval(gateTick); agreeGate(true); return; }
    paintRing();
  }
  function stopGate() { if (E && E.gate) { E.gate.run = false; clearInterval(gateTick); } }
  // The footer's re-run (stabbur-refurbishing-fixes D1/D2): re-ask with the
  // note's text as it reads NOW, without leaving the gate. Stops a running
  // countdown for good. A press while a re-ask is in flight does nothing.
  // Not a way back into prefill() — its `Continue first` refusal stands.
  function rerunGate() {
    const G = E && E.gate;
    if (!G || !G.open || G.mode !== 'pick' || G.loading) return;
    stopGate();
    G.loading = true; G.error = null; G.picked = false;
    const stored = gateStored();
    G.cands = stored ? [{ ...stored, note: true }] : []; G.sel = stored ? 0 : -1;
    gateLookup(E.f.text.trim(), G.force, true);
  }
  const gateStale = () => { const G = E && E.gate; return !!(G && G.open && G.mode === 'pick' && !G.loading && E.f.text.trim() !== G.query); };
  // The stale marks follow the text field as it is typed in, without a
  // full render (which would steal the caret from #f_text).
  function paintGateStale() {
    const st = gateStale();
    const q = app.querySelector('[data-gq]'); if (q) { q.classList.toggle('stale', st); q.title = st ? 'the list is older than the text — press ↻ to re-ask' : 'the query smia answered'; }
    const b = app.querySelector('[data-act="g-rerun"]'); if (b) { b.classList.toggle('sug', st); if (!b.disabled) b.title = `ask again for “${E.f.text.trim()}”`; }
  }
  // Continue: the agreed headword, part of speech and paradigm land in the
  // Word section, then Stage 2 asks every other kind for THAT headword
  // with the part of speech as smia's hint (SM14).
  // `auto`: the countdown pressed Continue, not the operator.
  async function agreeGate(auto) {
    const G = E && E.gate;
    if (!G || !G.open) return;
    clearInterval(gateTick);
    const e0 = E;
    const ctx = gateCtx();
    const c = G.mode === 'edit' ? G.edit : G.cands[G.sel];
    if (c && !c.note) {
      const pos = c.pos || '';
      E.f.headword = String(c.hw || '').trim();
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
    // PN2: on a phone, Continue (pressed, Enter, or automatic — this is the
    // one place all three funnel through) moves the editor from the Word
    // tab to the Sound tab, per context, unless the operator switched it off
    // in Settings → Prefill.
    if (S.vp === 'phone' && ((settings().prefill || {}).next_tab_after_continue || {})[ctx] !== false) S.tab = 'sound';
    render();
    afterEdit(auto);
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
    // note-list-filters NL2: a stored `${k}_quick` is resolved to a concrete
    // `from` right here — every load of the queue, so "last 7 days" always
    // means the seven days before THIS moment, never a frozen window.
    const resolved = resolvedFilterParams((queue && queue.filters) || {});
    Object.entries(resolved).forEach(([k, v]) => {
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
    flushOpen(); // picking another queue leaves the note too
    T.loading = true; E = null; S.sheet = null;
    render();
    await settling();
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
    flushOpen(); // anything typed while the last action ran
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
  async function saveTriage() {
    const e = E;
    if (!e || !e.id) return null;
    const r = await saveNow(e, () => payload(e.f, false, e));
    if (r.status !== 200) { toast(errMsg(r, 'Could not save')); return null; }
    return r.body;
  }
  async function triageAction(fn) {
    if (T.busy || !E) return;
    T.busy = true;
    try { await fn(); } catch (err) { console.error(err); toast(err.message); } finally { T.busy = false; }
  }
  const tActions = {
    async ready() {
      const e0 = E;
      const r = await saveNow(e0, () => ({ ...payload(e0.f, false, e0), status: 'ready' }));
      if (r.status !== 200) { toast(errMsg(r, 'Could not save')); return; }
      if (E !== e0) return; // left Triage meanwhile
      const text = E.f.text;
      T.history.push({ type: 'accept', index: T.index, noteId: E.id });
      T.index += 1;
      // PN4: closes any open suggestion sheet before the next note renders
      // (the Related drawer already closes — showTriageNote's newEditor()
      // calls xClose() for every navigation).
      S.sheet = null; S.menu = null;
      await showTriageNote();
      toast(`“${text}” is ready`);
    },
    async skip() {
      const e0 = E;
      if (autosaveOn() && !(await saveTriage())) return;
      if (E !== e0) return;
      T.history.push({ type: 'skip', index: T.index });
      T.index += 1;
      await showTriageNote();
      toast('Skipped');
    },
    async back() {
      const e0 = E;
      const saved = autosaveOn() ? await saveTriage() : E.stored;
      if (!saved || E !== e0) return;
      T.history.push({ type: 'sendback', index: T.index, noteId: E.id });
      T.queue.splice(T.index, 1);
      T.queue.push(saved);
      await showTriageNote();
      toast('Sent to the back of the queue');
    },
    async save() {
      const e0 = E;
      const saved = await saveTriage();
      if (saved) { adopt(e0, saved); toast('Saved'); }
    },
    // Everything `ready` does to the NOTE, and nothing it does to the
    // queue: the operator stays on this card (operator, 2026-11-23 —
    // "sometimes i just want to save and mark ready, not go to the next
    // note").
    async readyHere() {
      if (!E || !E.id) return;
      const e0 = E;
      const r = await saveNow(e0, () => ({ ...payload(e0.f, false, e0), status: 'ready' }));
      if (r.status !== 200) { toast(errMsg(r, 'Could not save')); return; }
      adopt(e0, r.body);
      toast(`Saved — “${r.body.text}” is ready`);
    },
    async del() {
      const id = E.id; const text = E.f.text;
      const e0 = E;
      const r = await alone([id], () => api(`/api/notes/${id}`, { method: 'DELETE' }), isDeleted);
      if (!isDeleted(r)) { toast(errMsg(r, 'Delete failed')); return; }
      dropFromQueue([id]);
      if (E !== e0) return;
      await showTriageNote();
      toast(`Deleted “${text}”`);
    },
    async dup() {
      const e0 = E;
      const r0 = await saveNow(e0, () => (isDirty(e0) ? payload(e0.f, false, e0) : null));
      if (r0 && r0.status !== 200) { toast(errMsg(r0, 'Could not save')); return; }
      const saved = e0.stored;
      const r = await api(`/api/notes/${saved.id}/duplicate`, { method: 'POST' });
      if (r.status !== 201) { toast(errMsg(r, 'Could not duplicate')); return; }
      if (E !== e0) return;
      S.copyOf[r.body.id] = saved.text;
      T.queue.splice(T.index + 1, 0, r.body);
      adopt(e0, saved);
      toast('Duplicated — the copy is next in the queue');
    },
  };
  // Steps back over the most recent accept / skip / send-to-back (an accept
  // stays ready, a delete is not undoable).
  // The card being left is autosaved first when the setting says so.
  async function goPrevious() {
    const entry = T.history.pop();
    if (!entry) { toast('Nothing to go back to'); return; }
    const e0 = E;
    if (E && autosaveOn()) await saveTriage();
    if (E !== e0 || S.page !== 'triage') return;
    if (entry.type === 'sendback') {
      const idx = T.queue.findIndex((n) => n.id === entry.noteId);
      if (idx !== -1) { const [n] = T.queue.splice(idx, 1); T.queue.splice(entry.index, 0, n); }
    } else {
      // An accept is NOT un-done (NA6 / D176): a ready note never goes back
      // to draft — going back just reopens it, still ready.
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
    const e0 = E;
    const r = await saveNow(e0, () => (isDirty(e0) ? payload(e0.f, true, e0) : null));
    if (r && r.status !== 200) { toast(errMsg(r, 'Could not save')); return; }
    if (r) adopt(e0, r.body);
    toast('Saved');
  }
  async function duplicateNote() {
    const e0 = E;
    const r0 = await saveNow(e0, () => (isDirty(e0) ? payload(e0.f, true, e0) : null));
    if (r0 && r0.status !== 200) { toast(errMsg(r0, 'Could not save before duplicating')); return; }
    if (r0) adopt(e0, r0.body);
    const r = await api(`/api/notes/${e0.id}/duplicate`, { method: 'POST' });
    if (r.status !== 201) { toast(errMsg(r, 'Could not duplicate')); return; }
    if (E !== e0) return;
    S.copyOf[r.body.id] = E.f.text;
    S.pendingToast = 'Duplicated — opened copy';
    location.hash = `#/notes/${r.body.id}`;
  }
  const isDeleted = (r) => r.status === 204 || r.status === 200;
  async function deleteNote() {
    const e0 = E; const text = E.f.text;
    const r = await alone([e0.id], () => api(`/api/notes/${e0.id}`, { method: 'DELETE' }), isDeleted);
    if (!isDeleted(r)) { toast(errMsg(r, 'Delete failed')); return; }
    if (E !== e0) { toast(`Deleted “${text}”`); return; }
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
    if (md.awayReady) body.replace = { [md.awayId]: ci.C.id };
    sh.busy = true; sh.confirm = false; render();
    const e0 = E;
    const r = await alone([md.keepId, md.awayId, md.awayReady && ci.C.id], () => api('/api/notes/merge', jsonReq('POST', body)), (x) => x.status === 200);
    // A sheet closed meanwhile does not undo the merge: the open note still
    // has to show what it now holds.
    if (editorSide ? E !== e0 : S.sheet !== sh) return;
    sh.busy = false;
    if (r.status !== 200) { render(); toast(errMsg(r, 'Merge failed')); return; }
    const deleted = r.body.deleted_ids || body.absorbed_ids;
    const n = ci.cnt;
    const refillMsg = md.awayReady ? `Merged ${n} field${n === 1 ? '' : 's'} into “${md.keep.text}” · replaced “${md.away.text}” with “${ci.C.text}”` : '';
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
    // A sheet's "Order follows Settings · IPA" lands on that section.
    if (S.setPick) {
      const el = app.querySelector(`#set-${CSS.escape(S.setPick)}`); const sc = scroller();
      if (el && sc) sc.scrollTop = el.offsetTop - 12;
      setTimeout(() => { S.setPick = null; }, 1700);
    }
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
  let routeSeq = 0;
  async function router() {
    const mine = ++routeSeq;
    flushOpen(); // reads the open pill from the page, so before anything changes
    const r = parseHash();
    stopAudio();
    S.page = r.page; S.id = r.id || null;
    S.sheet = null; S.menu = null; S.confirm = null; S.pick = null; S.tab = 'word'; S.dpop = false; S.sact = null; S.spop = null;
    xClose(); X.fresh = null;
    E = null; S.notFound = false;
    if (r.page === 'triage') T.loading = true;
    if (S.pendingToast) { toast(S.pendingToast); S.pendingToast = null; }
    render({ top: true });
    // The page being entered may show the note just left.
    const saves = settling();
    if (saves) { await saves; if (mine !== routeSeq) return; }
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
  // Which section's status line a list reports on (SM30/SM36).
  const LIST_STATUS = { 'dia:ipa': 'ipa', ipa: 'ipa', 'dia:audio': 'audio', tts: 'audio', links: 'audio', expressions: 'expressions' };
  function saveProviderList(ul) {
    const kind = ul.dataset.kind;
    const items = [...ul.children];
    const order = items.map((li) => li.dataset.p);
    const disabled = items.filter((li) => li.classList.contains('off')).map((li) => li.dataset.p);
    // A dialect list is its section's `dialects` (ipa / audio), not a
    // provider list.
    if (kind.startsWith('dia:')) {
      const sec = kind.slice(4);
      return patchSection(sec, { dialects: { order, disabled } }, LIST_STATUS[kind]);
    }
    const statusKey = LIST_STATUS[kind] || kind;
    // Optimistic: the page already shows this order, so S.settings is made
    // to agree with it before the request goes out. `primary` is derived the
    // same way the server derives it — the first enabled provider.
    const apply = () => {
      const s = settings();
      const prov = { ...(s.providers || {}) };
      prov[kind] = { ...(prov[kind] || {}), order, disabled, primary: order.find((pr) => !disabled.includes(pr)) || null };
      S.settings = { ...s, providers: prov };
    };
    return saveSettings(statusKey, apply, { providers: { [kind]: { order, disabled } } });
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
  // SM20/SR3/SR5/SR6, as the senses mockup: a suggestion dropped ON a sense
  // merges, in a GAP adds; senses reorder; a pill dragged onto a sense joins
  // that language, into a gap splits it out; an example (the note's own, a
  // suggestion's or a Related candidate's) moves between senses and the
  // Unsorted tray. Phone has no drag (the ⋯ menus and the action sheets do
  // the same).
  let SDR = null; let sOver = null;
  function sDropOk(d, z) {
    const cut = z.indexOf(':'); const zk = cut < 0 ? z : z.slice(0, cut); const zv = cut < 0 ? '' : z.slice(cut + 1);
    if (d.kind === 'sug') return zk === 'card' || zk === 'gap';
    if (d.kind === 'card') return zk === 'gap';
    if (d.kind === 'pill') return (zk === 'card' && zv !== d.c) || zk === 'gap';
    if (d.kind === 'ex' && zk === 'row') return zv.split(':')[0] === d.a;
    if (d.kind === 'ex') return (zk === 'card' && zv !== d.a) || zk === 'gap' || (zk === 'tray' && d.a !== 'tray');
    if (d.kind === 'rl') return zk === 'card' || zk === 'gap';
    if (d.kind === 'sugex' || d.kind === 'rex') return zk === 'card' || zk === 'gap' || zk === 'tray';
    return false;
  }
  // The nearest zone that ACCEPTS the drag, not the nearest zone: an example
  // row sits inside its sense, and only takes examples of its own list.
  function sZone(t) {
    let z = t && t.closest && t.closest('[data-drop]');
    while (z && !sDropOk(SDR, z.dataset.drop)) z = z.parentElement && z.parentElement.closest('[data-drop]');
    return z || null;
  }
  // Which half of a row the pointer is in, and the index an example taken
  // from `from` ends up at when dropped there.
  const rowSide = (z, y) => { const r = z.getBoundingClientRect(); return y < r.top + r.height / 2 ? 'b' : 'a'; };
  const exDropAt = (from, j, side) => { const at = j + (side === 'a' ? 1 : 0); return from < at ? at - 1 : at; };
  const sUnmark = (z) => { if (z) z.classList.remove('over', 'ins-b', 'ins-a'); };
  const sHint = (d, id) => {
    const n = circ(sIdx(id) + 1);
    if (d.kind === 'sug') return `Merge into ${n}`;
    if (d.kind === 'pill') return `${d.l.toUpperCase()} → ${n}`;
    return `→ ${n}`;
  };
  function sEndDrag() {
    const pend = SDR && SDR.pend;
    SDR = null; sOver = null;
    delete app.dataset.drag;
    if (pend) scheduleRender();
  }
  app.addEventListener('dragstart', (e) => {
    const t = e.target.closest && e.target.closest('[data-dg]');
    if (!t || !E) return;
    const p = t.dataset.dg.split(':'); const kind = p[0];
    if (kind === 'pill') SDR = { kind, c: p[1], l: p[2], i: +p[3] };
    else if (kind === 'sugex' || kind === 'rl' || kind === 'rex') SDR = { kind, key: p.slice(1).join(':') };
    else SDR = { kind, a: p[1], b: p[2] };
    // D7: a take's payload is resolved when the drag starts, not on drop.
    if (kind === 'sug') SDR.pay = resolveTake('sug', SDR.a);
    else if (SDR.key !== undefined) SDR.pay = resolveTake(kind, SDR.key);
    // D8: a drag is not "working in" a row — the sense it empties may go.
    E.sx.hold = null;
    S.sact = null; S.spop = null;
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', t.dataset.dg);
    const img = kind === 'card' ? t.closest('.sn') : kind === 'pill' ? t : kind === 'ex' ? t.closest('.ex2') : (t.closest('.xs, .sx, .xe') || t);
    if (img && img !== t) e.dataTransfer.setDragImage(img, 14, 14);
    setTimeout(() => { if (!SDR) return; app.dataset.drag = kind; if (img) img.classList.add('dragsrc'); }, 0);
  });
  app.addEventListener('dragover', (e) => {
    if (!SDR) return;
    const z = sZone(e.target);
    if (!z) { sUnmark(sOver); sOver = null; return; }
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    if (z.dataset.drop.startsWith('row:')) {
      // No line where dropping would change nothing.
      const side = rowSide(z, e.clientY); const j = +z.dataset.drop.split(':')[2];
      if (sOver !== z) { sUnmark(sOver); sOver = z; }
      const moves = exDropAt(+SDR.b, j, side) !== +SDR.b;
      z.classList.toggle('ins-b', moves && side === 'b'); z.classList.toggle('ins-a', moves && side === 'a');
      return;
    }
    if (sOver !== z) {
      sUnmark(sOver);
      sOver = z; z.classList.add('over');
      if (z.dataset.drop.startsWith('card:')) z.dataset.hint = sHint(SDR, z.dataset.drop.slice(5));
    }
  });
  app.addEventListener('drop', (e) => {
    if (!SDR) return;
    const z = sZone(e.target);
    if (!z) return;
    e.preventDefault();
    const d = SDR;
    const at = z.dataset.drop.startsWith('row:') ? `${z.dataset.drop}:${rowSide(z, e.clientY)}` : z.dataset.drop;
    sEndDrag();
    sPerform(d, at);
    render();
    // A Related-drawer pull's "Used" mark lives in the drawer's own DOM
    // (xLayer), which render() does not touch.
    if (d.kind === 'rl' || d.kind === 'rex') renderXList();
  });
  app.addEventListener('dragend', () => { if (!SDR) return; sEndDrag(); render(); });

  /* ------------------------------------------------------------ events -- */
  async function openSuggest(kind) {
    xClose();
    S.sheet = { kind, anim: true }; S.pick = null; S.menu = null;
    const st = E.cands[kind];
    const q = defaultQuery(kind);
    if (!st || !st.fetched || (st.q !== q && !st.edited)) {
      if (st) { st.pq = {}; st.pc = {}; st.pqOpen = {}; }
      if (kind === 'definitions' && st && st.q !== q) E.sx.used = {};
      fetchKind(kind, { q });
    }
    render();
    // SM28: when the audio sheet loads, only the Prefill pick's bytes are
    // fetched, to preview it.
    if (kind === 'audio') audioSheetLoaded();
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
    render(); afterEdit();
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
    render(); afterEdit();
    toast('Captured from clipboard');
  }

  document.addEventListener('click', (e) => {
    if (!app.contains(e.target)) return;
    // Item F's layer (and its pill, toast buttons and Settings control)
    // handles its own clicks and never re-renders the page.
    const xb = e.target.closest('[data-act]');
    if (xLayer.contains(e.target) || (xb && xb.dataset.act.startsWith('x-'))) { xClick(e); return; }
    const b = e.target.closest('[data-act]');
    if (!b && S.dpop && S.vp === 'desktop' && !e.target.closest('.dupwrap')) {
      S.dpop = false;
      if (!e.target.closest('a[href]')) { S.menu = S.confirm = S.pick = null; render(); return; }
    }
    if (!b) {
      // NA1: a click inside the open picker popover — a date field's
      // segment or its calendar icon — is using it, not leaving it.
      if (S.pick && menuEl.contains(e.target)) return;
      if (e.target.closest('a[href]')) { S.menu = S.confirm = S.pick = null; return; }
      if (S.sact || S.spop) { if (!e.target.closest('.menu')) { S.sact = S.spop = null; render(); } return; }
      if (S.menu || S.confirm || S.pick) { S.menu = S.confirm = S.pick = null; render(); }
      return;
    }
    if (b.disabled) return;
    const a = b.dataset.act; const v = b.dataset.v;
    // note-list-filters: the shared filter component's data-ctx ('n' or
    // 'q') and data-k, read once here for every fst/fmt/pr/dq/sc/so/rm case.
    const ctx = b.dataset.ctx; const k = b.dataset.k;
    // Clicking into a sense's own text edits it; it does not fold the row.
    if (a === 's-exp' && e.target.closest('[contenteditable]')) return;
    const sMenuWas = S.sact || S.spop;
    if (sMenuWas && !['s-use', 's-exuse', 's-cmenu', 's-emenu', 's-pmenu'].includes(a)) { S.sact = null; S.spop = null; }
    // The desktop identical-notes popover closes on any click outside it.
    if (S.dpop && S.vp === 'desktop' && !b.closest('.dupwrap')) S.dpop = false;
    if ((S.menu || S.confirm) && !b.closest('.pop') && !['menu', 't-del', 'n-del', 'grdel'].includes(a)) { S.menu = S.confirm = null; }
    // A custom desktop popover (Has/missing, Created, Updated) stays open
    // while its own buttons are clicked — only 'pickv'/'pick' do for the
    // generic list ones, so the presence/date acts need the same exemption.
    if (S.pick && !['pickv', 'pick', 'pr', 'dq'].includes(a)) S.pick = null;
    const st = E && S.sheet && E.cands[S.sheet.kind];
    switch (a) {
      case 'go': go(v); break;
      case 'tab': S.tab = v; render(); break;
      case 'pick': if (S.pick && S.pick.k === b.dataset.pick) S.pick = null; else openPick(b); render(); break;
      case 'pickv': {
        const D = pickDef(S.pick.k);
        const e0 = E; const was = E && canon(payload(E.f, false));
        if (D) D.set(v);
        if (E && E === e0 && canon(payload(E.f, false)) !== was) E.armed = true;
        if (!D || !D.multi) S.pick = null;
        render();
        if (E && D && S.pick === null && E.customPos) app.querySelector('#f_posc')?.focus();
        break;
      }
      case 'sheet': openSuggest(b.dataset.kind); break;
      case 'close': if (S.sheet && S.sheet.kind === 'dups') S.dpop = false; S.sheet = null; render(); break;
      case 'rerun': if (st) { S.sheet.spin = true; st.edited = st.q !== defaultQuery(S.sheet.kind); fetchKind(S.sheet.kind, { force: true }).then(() => { if (S.sheet && S.sheet.kind === 'audio') audioSheetLoaded(); if (S.sheet) { S.sheet.spin = false; const ov = Object.keys(st.pq).filter((p) => st.pq[p] && st.pq[p].trim() && st.pq[p].trim() !== st.q).length; toast(`Ran ${enabledFor(S.sheet.kind).length} providers${ov ? ` · ${ov} with its own query` : ''}`); } }); render(); } break;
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
      // ---- the IPA / Audio sheets (Item D)
      case 'aplay': { const c = st && st.P[b.dataset.p] && st.P[b.dataset.p].list[+b.dataset.i]; if (c) audPlay(c); break; }
      case 'dh': S.sheet.dh = S.sheet.dh || {}; S.sheet.dh[v] = b.getAttribute('aria-expanded') === 'false' ? true : false; render(); break;
      case 'go-set': S.setPick = v; go('settings'); break;
      case 'cplay': previewToggle(b.dataset.key, b.dataset.url); break;
      case 'play': playSelection(); break;
      case 'tradd': E.f.translations.push({ lang: (settings().default_target_langs || [])[0] || 'en', text: '' }); render(); { const A = app.querySelectorAll('[data-f="trt"]'); A[A.length - 1]?.focus(); } afterEdit(); break;
      case 'trdel': E.f.translations.splice(+b.dataset.i, 1); render(); afterEdit(); break;
      case 'clip': clipCapture(); break;
      case 'upload': document.getElementById('fileIn').click(); break;
      case 'rsearch': runReuse(); break;
      case 'rattach': {
        const n = S.sheet && S.sheet.reuse && (S.sheet.reuse.rows || []).find((x) => x.id === v);
        if (!n) break;
        setAudio(n.audio_blob, `note · ${n.text}`, `note “${n.text}”`);
        S.sheet = null; render(); afterEdit(); toast(`Attached the recording from “${n.text}”`);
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
      // NA5: the Alternative spelling blocks.
      case 'v-add': {
        E.f.variants.push({ headword: '', inflections: {} });
        E.vFresh = E.f.variants.length - 1;
        render(); afterEdit();
        app.querySelector(`#f_vhw${E.f.variants.length - 1}`)?.focus();
        break;
      }
      case 'v-chip': {
        E.f.variants.push({ headword: spPrefix() + v, inflections: {} });
        E.vFresh = E.f.variants.length - 1;
        render(); afterEdit();
        fillVariant(E.f.variants.length - 1);
        break;
      }
      case 'v-rm': {
        const i = +v;
        if (!E.f.variants[i]) break;
        sSnap();
        E.f.variants.splice(i, 1);
        render(); afterEdit();
        toastUndo('Alternative spelling removed');
        break;
      }
      case 'v-swap': swapVariant(+v); break;
      case 'v-fill': fillVariant(+v); break;
      case 'unlinkrule': E.f.grammar_rule_id = null; S.tab = 'meaning'; render(); afterEdit(); break;
      case 'simopen': go(`notes/${v}`); break;
      case 'menu': S.menu = S.menu ? null : (S.page === 'triage' ? 'triage' : 'note'); S.confirm = null; render(); break;
      // NA6 / D176: Delete on a READY note opens Replace — never a delete.
      case 't-del': case 'n-del':
        S.menu = null;
        if (E && E.id && E.stored && E.stored.status === 'ready' && !E.stored.deleted_at) { openRp('replace'); break; }
        S.confirm = 'delete'; render(); break;
      case 'rpcommit': if (S.sheet && S.sheet.rf && S.sheet.rf.draft) { S.sheet.confirm = true; render(); } break;
      case 'rpyes': runRp(); break;
      case 'n-back': if (E && E.id && E.stored && E.stored.status === 'ready' && !E.stored.deleted_at) openRp('back'); break;
      case 'mwith': openMwith(''); break;
      case 'mwpick': { const o = S.sheet && S.sheet.rows && S.sheet.rows.find((x) => x.id === v); if (o) openMergeWith(o); break; }
      case 'mwback':
        if (S.sheet && S.sheet.kind === 'merge') openMwith(S.sheet.mq);
        else { S.sheet = { kind: 'similar', anim: false, open: null, take: {}, dir: 'in' }; render(); }
        break;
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
      case 'prefill': if (E) E.armed = true; prefill(); break;
      case 'prefill-force': S.menu = null; if (E) E.armed = true; render(); prefill(true); break;
      case 'status': if (v !== 'ready' && E.stored && E.stored.status === 'ready') break; E.f.status = v; render(); break;
      case 'save': saveNote(); break;
      case 'save-retry': retryFailed(); break;
      case 'save-drop': CHAINS.forEach((c) => { c.failed = null; }); paintFailed(); break;
      case 'dup': S.menu = null; render(); duplicateNote(); break;
      case 'new-save': createNote(v); break;
      case 'open': go(`notes/${v}`); break;
      case 'fsheet': S.sheet = { kind: 'filters', anim: true }; render(); break;
      // note-list-filters NL1: ctx routes to N.F ('n') or the queue editor's
      // filters ('q') — a fetch only ever follows a Notes-list ('n') change.
      case 'fst': { const F = ctxF(ctx); setSingle(F, k, v); if (ctx === 'n') { N.offset = 0; fetchNotes(); } render(); break; }
      case 'fmt': { const F = ctxF(ctx); toggleMulti(F, k, v); if (ctx === 'n') { N.offset = 0; fetchNotes(); } render(); break; }
      case 'pr': { const F = ctxF(ctx); const cur = F[k] || 'any'; if (cur === v || v === 'any') delete F[k]; else F[k] = v; if (ctx === 'n') { N.offset = 0; fetchNotes(); } render(); break; }
      case 'dq': { const F = ctxF(ctx); setDateQuick(F, k, v); if (ctx === 'n') { N.offset = 0; fetchNotes(); } render(); break; }
      case 'sc': { const F = ctxF(ctx); toggleScope(F, v); if (ctx === 'n') { N.offset = 0; fetchNotes(); } render(); break; }
      case 'so': { setSortFor(ctx, v); if (ctx === 'n') { N.offset = 0; fetchNotes(); } render(); break; }
      case 'hs': setSortFor('n', v); N.offset = 0; fetchNotes(); render(); break;
      case 'rm': {
        if (k === 'pres') delete N.F[v];
        else if (k === 'created' || k === 'updated') { delete N.F[`${k}_quick`]; delete N.F[`${k}_from`]; delete N.F[`${k}_to`]; }
        else if (FDEF[k] && FDEF[k].single) delete N.F[k];
        else toggleMulti(N.F, k, v);
        N.offset = 0; fetchNotes(); render(); break;
      }
      case 'freset': { const q = N.F.q; const scope = N.F.scope; N.F = blankFilters(); if (q) N.F.q = q; if (scope) N.F.scope = scope; N.sort = 'updated_desc'; N.sortExplicit = false; N.offset = 0; fetchNotes(); render(); break; }
      case 'pg': { const p = Math.max(1, Number(v)); N.offset = (p - 1) * notesRowsPerPage(); fetchNotes(); app.querySelector('.scroll').scrollTop = 0; break; }
      case 'triage-these': {
        T.adhoc = { adhoc: true, name: 'These results', filters: { ...N.F }, sort: effectiveSort('n') };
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
      case 'g-rerun': rerunGate(); break;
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
      case 'g-reopen': if (E) E.armed = true; prefill(); break;
      // ---- the senses editor (Item C)
      case 's-exp': E.sx.open[b.dataset.c] = !E.sx.open[b.dataset.c]; render(); break;
      case 's-cg': E.sx.cg[v] = b.getAttribute('aria-expanded') !== 'true'; render(); break;
      case 's-use': {
        const pay = resolveTake('sug', b.dataset.s);
        if (!pay) { toast('That suggestion is no longer in the list — nothing to add'); render(); break; }
        S.spop = null; S.sact = { id: b.dataset.s, pay, at: S.vp === 'desktop' ? sAnchor(b) : null }; render(); break;
      }
      // SR5: one suggestion example, taken alone.
      case 's-exuse': {
        // data-v is the used-mark key `sugex:<sugId>:<exIndex>`; the take key is its suffix.
        const key = v.startsWith('sugex:') ? v.slice(6) : v;
        const pay = resolveTake('sugex', key);
        if (!pay) { toast('That example is no longer in the list — nothing to add'); render(); break; }
        S.spop = null; S.sact = { kind: 'sugex', key, pay, at: S.vp === 'desktop' ? sAnchor(b) : null }; render(); break;
      }
      case 's-new': {
        if (!sMenuWas) break;
        if (sMenuWas.kind === 'sugex') sPerform({ kind: 'sugex', key: sMenuWas.key, pay: sMenuWas.pay }, `gap:${E.f.senses.length}`);
        else if (sMenuWas.id) sPerform({ kind: 'sug', a: sMenuWas.id, pay: sMenuWas.pay }, `gap:${E.f.senses.length}`);
        render(); break;
      }
      case 's-merge': {
        if (!sMenuWas) break;
        const z = v === 'tray' ? 'tray' : `card:${v}`;
        if (sMenuWas.kind === 'sugex') sPerform({ kind: 'sugex', key: sMenuWas.key, pay: sMenuWas.pay }, z);
        else if (sMenuWas.id) sPerform({ kind: 'sug', a: sMenuWas.id, pay: sMenuWas.pay }, z);
        render(); break;
      }
      case 's-undo': sUndo(); render(); renderXList(); afterEdit(); break;
      case 's-redo': sRedo(); render(); renderXList(); afterEdit(); break;
      case 's-close2': render(); break;
      case 's-cmenu': S.sact = null; S.spop = { kind: 'card', c: b.dataset.c, at: S.vp === 'desktop' ? sAnchor(b) : null }; render(); break;
      case 's-emenu': S.sact = null; S.spop = { kind: 'ex', c: b.dataset.c, i: +b.dataset.i, at: null }; render(); break;
      // SR3: pill editing (desktop) and the phone action sheet.
      case 's-pedit': E.sx.edit = { c: b.dataset.c, l: b.dataset.l, i: +b.dataset.i }; render(); focusPed(`${b.dataset.c}:${b.dataset.l}:${b.dataset.i}`); break;
      case 's-padd': E.sx.edit = { c: b.dataset.c, l: b.dataset.l, i: 'new' }; render(); focusPed(`${b.dataset.c}:${b.dataset.l}:new`); break;
      case 's-pdel': {
        const s = sCard(b.dataset.c); if (!s) break;
        sSnap(); const arr = s.definition[b.dataset.l];
        if (arr) { arr.splice(+b.dataset.i, 1); if (!arr.length) delete s.definition[b.dataset.l]; }
        toastUndo('Deleted'); render(); afterEdit(); break;
      }
      case 's-pmenu': S.sact = null; S.spop = { kind: 'pill', c: b.dataset.c, l: b.dataset.l, i: +b.dataset.i, at: null }; render(); break;
      case 's-pmedit': { if (!sMenuWas) break; E.sx.edit = { c: sMenuWas.c, l: sMenuWas.l, i: sMenuWas.i }; render(); focusPed(`${sMenuWas.c}:${sMenuWas.l}:${sMenuWas.i}`); break; }
      case 's-pmto': {
        if (!sMenuWas) break;
        const z = v === 'new' ? `gap:${E.f.senses.length}` : `card:${v}`;
        sPerform({ kind: 'pill', c: sMenuWas.c, l: sMenuWas.l, i: sMenuWas.i }, z); render(); break;
      }
      case 's-pmdel': {
        if (!sMenuWas) break;
        const s = sCard(sMenuWas.c);
        if (s) { sSnap(); const arr = s.definition[sMenuWas.l]; if (arr) { arr.splice(sMenuWas.i, 1); if (!arr.length) delete s.definition[sMenuWas.l]; } toastUndo('Deleted'); }
        render(); afterEdit(); break;
      }
      case 's-mv': {
        if (!sMenuWas) break;
        const i = sIdx(sMenuWas.c); const j = i + Number(v);
        if (j < 0 || j >= E.f.senses.length) break;
        sSnap(); const [x] = E.f.senses.splice(i, 1); E.f.senses.splice(j, 0, x);
        toastUndo(`Moved to ${circ(j + 1)}`); render(); afterEdit(); break;
      }
      case 's-split': if (sMenuWas) sPerform({ kind: 'splitlang', c: sMenuWas.c, l: b.dataset.l }, `gap:${sIdx(sMenuWas.c) + 1}`); render(); break;
      case 's-cdel': { if (!sMenuWas) break; sSnap(); const n = sIdx(sMenuWas.c) + 1; delSense(sMenuWas.c); toastUndo(`Deleted ${circ(n)}`); render(); afterEdit(); break; }
      case 's-exto': {
        if (!sMenuWas) break;
        const z = v === 'tray' ? 'tray' : v === 'new' ? `gap:${E.f.senses.length}` : `card:${v}`;
        sPerform({ kind: 'ex', a: sMenuWas.c, b: sMenuWas.i }, z); render(); break;
      }
      case 's-exmv': if (sMenuWas && moveEx(sMenuWas.c, sMenuWas.i, sMenuWas.i + Number(v))) afterEdit(); render(); break;
      case 's-exdel': sSnap(); takeEx(b.dataset.c, +b.dataset.i); toastUndo('Deleted'); render(); afterEdit(); break;
      case 's-exadd': { const c = sCard(b.dataset.c); if (!c) break; c.examples.push({ nb: '' }); render(); focusEd(`ex:${c._id}:${c.examples.length - 1}`); break; }
      case 's-ldel': { const c = sCard(b.dataset.c); if (!c) break; sSnap(); delete c.definition[b.dataset.l]; render(); afterEdit(); break; }
      case 's-addlang': {
        const c = sCard(b.dataset.c); if (!c) break;
        c.definition[b.dataset.l] = c.definition[b.dataset.l] || [];
        E.sx.edit = { c: c._id, l: b.dataset.l, i: 'new' };
        render(); focusPed(`${c._id}:${b.dataset.l}:new`); break;
      }
      case 's-add': {
        const c = newSense({ def: {} }); E.sx.open[c._id] = true; E.sx.edit = { c: c._id, l: 'nb', i: 'new' };
        render(); focusPed(`${c._id}:nb:new`); break;
      }
      case 's-grp': patchSection('definitions', { grouping: v }, 'definitions'); break;
      // ---- Settings → Refresh providers
      //
      // stabbur reuses smia's provider catalogue for up to a minute, and
      // there was no handle on that timer: a provider smia had just gained
      // simply did not appear, with nothing on the page to press. This
      // re-asks smia now. It also REPORTS what stabbur dropped on its own
      // account (settings_store.EXCLUDED_PROVIDERS), because a provider
      // missing for that reason looks identical to a stale cache and no
      // amount of refreshing will ever change it.
      case 'prov-refresh': refreshProviders(); break;
      // ---- Settings → Prefill / Definitions
      case 'pf-open': { const on = (settings().prefill || {}).on_open || {}; const cur = on[b.dataset.k] === true || (b.dataset.k === 'triage' && on.triage !== false); patchSection('prefill', { on_open: { [b.dataset.k]: !cur } }, 'prefill'); break; }
      case 'pf-delay': { const cur = ((settings().prefill || {}).auto_continue || {})[b.dataset.k] || 0; patchSection('prefill', { auto_continue: { [b.dataset.k]: Math.max(0, Math.min(30, cur + Number(v))) } }, 'prefill'); break; }
      case 'pf-tab': { const nt = (settings().prefill || {}).next_tab_after_continue || {}; patchSection('prefill', { next_tab_after_continue: { [b.dataset.k]: nt[b.dataset.k] === false } }, 'prefill'); break; }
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

  // stabbur-refurbishing-fixes D8: which sense row the operator is working
  // in. A pointer or focus landing inside a row holds that row against the
  // live empty-sense removal; landing anywhere else releases it, and the
  // next render (or the click below) removes it if it is empty.
  const sHoldId = (t) => { const row = t && t.closest ? t.closest('[data-card]') : null; return row ? row.dataset.card : null; };
  const sSweepPending = () => !!(E && E.sx && Array.isArray(E.f.senses) && E.f.senses.some((c) => c._id !== E.sx.hold && !(E.sx.edit && E.sx.edit.c === c._id) && senseEmpty(c)));
  app.addEventListener('pointerdown', (e) => { if (E && E.sx && editorCtx()) E.sx.hold = sHoldId(e.target); }, true);
  app.addEventListener('focusin', (e) => {
    if (!E || !E.sx || !editorCtx()) return;
    const id = sHoldId(e.target); if (id === E.sx.hold) return;
    E.sx.hold = id;
    if (sSweepPending()) setTimeout(() => { if (sSweepPending()) render(); }, 0);
  }, true);
  // A click that renders nothing itself (into a contenteditable, onto a
  // blank area) still lets go of the previous row.
  document.addEventListener('click', () => { if (editorCtx() && sSweepPending()) setTimeout(() => { if (sSweepPending()) render(); }, 0); });
  // SR3: a pill's inline edit commits on blur (Enter/Esc/"," all blur it
  // first — see the keydown handler below).
  app.addEventListener('focusout', (e) => {
    const el = e.target;
    // NA1: the render held back while a date bound was typed into runs once
    // focus leaves it (unless it moves to the other bound of the same block,
    // which the next tick's check sees as still typing).
    if (dateHold && el && el.dataset && el.dataset.in) { setTimeout(() => { if (dateHold && !typingDate()) { dateHold = false; render(); } }, 0); return; }
    if (!el || !el.dataset || el.dataset.ped == null || !E) return;
    if (pedCancel) { pedCancel = false; if (E.sx.edit && E.sx.edit.fold) unfoldPed(); E.sx.edit = null; render(); return; }
    commitPed(el);
  });
  document.addEventListener('input', (e) => {
    const el = e.target;
    if (xLayer.contains(el)) { xInput(e); return; }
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
    if (f === 'search') { N.F.q = el.value; N.offset = 0; fetchNotesSoon(); return; }
    if (f === 'mwq') {
      const sh = S.sheet;
      if (sh && sh.kind === 'mwith') { sh.q = el.value; clearTimeout(mwTimer); mwTimer = setTimeout(() => fetchMwith(sh), 200); }
      return;
    }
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
      if (!CSS.supports('field-sizing', 'content')) { el.style.height = 'auto'; el.style.height = `${el.scrollHeight}px`; }
      if (gateOpen()) paintGateStale();
    } else if (f === 'headword') { F.headword = el.value; }
    else if (f === 'ipa') { F.transcription = el.value; }
    else if (f === 'posc') {
      F.pos = el.value.trim();
      const np = app.querySelector('.nopara');
      if (np && !SHAPES[F.pos]) np.textContent = F.pos ? `No paradigm for ${F.pos}` : 'Choose a part of speech to see its paradigm';
    }
    else if (f === 'infl') { F.inflections[el.dataset.k] = el.value; }
    else if (f === 'vhw') { const x = F.variants[+el.dataset.i]; if (x) x.headword = el.value; }
    else if (f === 'vinf') { const x = F.variants[+el.dataset.i]; if (x) x.inflections[el.dataset.k] = el.value; }
    else if (f === 'trt') { F.translations[+el.dataset.i].text = el.value; }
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
    // note-list-filters NL2: a Created/Updated date-range input (ctx 'n' or
    // 'q'), typing an absolute bound clears that range's quick chip.
    if (el.dataset && el.dataset.in && el.dataset.k) {
      const F = el.dataset.ctx === 'q' ? (S.sheet && S.sheet.qe && S.sheet.qe.filters) : N.F;
      if (F) {
        // NA1: the focused input is never rebuilt (render() keeps the picker
        // layer, or holds a sheet's render until blur) — the list re-filters
        // behind it and the typed bound stays exactly as typed.
        setDateBound(F, el.dataset.k, el.dataset.in, el.value);
        // A tick later: during this event Chrome may report no focused
        // element (a segment auto-advancing), which must not read as
        // "typing has stopped".
        if (el.dataset.ctx !== 'q') { N.offset = 0; fetchNotes(); }
        setTimeout(render, 0);
      }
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
    // NA5: a typed spelling takes the headword's own prefix shape (`å` on a
    // verb whose headword has it), as smia writes it and as a chip adds it;
    // a redraw shows its ✨ has a suggestion.
    if (f === 'vhw' && E) {
      const x = E.f.variants[+el.dataset.i];
      if (x && x.headword.trim() && spPrefix() && !/^å\s/i.test(x.headword.trim())) x.headword = spPrefix() + x.headword.trim();
      renderAfterClick(); afterEdit();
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
    // SR3: a pill's inline edit — Enter saves, Esc cancels, "," saves and
    // opens the next pill.
    if (t.dataset && t.dataset.ped != null) {
      if (e.key === 'Enter') { e.preventDefault(); t.blur(); return; }
      if (e.key === 'Escape') { e.preventDefault(); pedCancel = true; t.blur(); return; }
      if (e.key === ',') { e.preventDefault(); pedChain = true; t.blur(); return; }
      return;
    }
    // SR4: Ctrl+Z / Ctrl+Shift+Z / Ctrl+Y step through the senses undo/redo
    // stack — outside a text field, exactly like the rest of the app's
    // "not while typing" convention.
    if ((e.ctrlKey || e.metaKey) && E && !t.isContentEditable && !/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)) {
      const k = e.key.toLowerCase();
      if (k === 'z' && !e.shiftKey) { e.preventDefault(); sUndo(); render(); renderXList(); afterEdit(); return; }
      if ((k === 'z' && e.shiftKey) || k === 'y') { e.preventDefault(); sRedo(); render(); renderXList(); afterEdit(); return; }
    }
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
    if (e.key === 'Escape' && (X.menu || X.pop || X.open)) {
      if (X.menu) { X.menu = null; renderXMenu(); } else if (X.pop) xClosePop(); else xClose();
      return;
    }
    if (xLayer.contains(t)) return;
    if (e.key === 'Enter' && gateOpen() && !S.sheet && !/^(TEXTAREA|BUTTON|A)$/.test(t.tagName)) { e.preventDefault(); agreeGate(); return; }
    if (e.key === 'Escape' && (S.sact || S.spop)) { S.sact = S.spop = null; render(); return; }
    if (e.key === 'Escape' && S.sheet && S.sheet.confirm) { S.sheet.confirm = false; render(); return; }
    if (e.key === 'Escape' && (S.sheet || S.menu || S.confirm || S.pick || S.dpop)) { S.sheet = S.menu = S.confirm = S.pick = null; S.dpop = false; render(); return; }
    // Triage keys (desktop hints, but they work wherever a keyboard is):
    // never while typing, never under a sheet or a confirmation.
    if (S.page !== 'triage' || !E || S.sheet || S.confirm || e.metaKey || e.ctrlKey || e.altKey) return;
    if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement && document.activeElement.tagName)) return;
    // A senses line or example (contenteditable) is typing too.
    if (document.activeElement && document.activeElement.isContentEditable) return;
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

  // PN1: a truncated paradigm label (`.mt th`) shows its full text as a
  // native `title` tooltip on desktop hover; a phone has no hover, so a
  // long-press on the same cell raises it as a toast instead.
  let labelPressTimer = null;
  app.addEventListener('pointerdown', (e) => {
    const th = e.target.closest && e.target.closest('.mt th[title]');
    if (th) labelPressTimer = setTimeout(() => toast(th.getAttribute('title')), 500);
  });
  document.addEventListener('pointerup', () => clearTimeout(labelPressTimer));
  document.addEventListener('pointercancel', () => clearTimeout(labelPressTimer));

  // PN5: keep `--app-h` (ui.css's `.device`) in sync with the viewport the
  // on-screen keyboard leaves visible — see the CSS comment on `.device`.
  function syncViewportHeight() {
    const vv = window.visualViewport;
    document.documentElement.style.setProperty('--app-h', `${Math.round(vv ? vv.height : window.innerHeight)}px`);
  }
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', syncViewportHeight);
    window.visualViewport.addEventListener('scroll', syncViewportHeight);
  }
  window.addEventListener('resize', syncViewportHeight);
  syncViewportHeight();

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
    if (X.open || X.pop) { X.menu = null; renderXSheet(); renderXPop(); renderXMenu(); }
  });
  window.addEventListener('hashchange', router);
  // With autosave on, only what it has not stored is worth a warning: a
  // failed save, a Ready not yet saved, a note never saved at all.
  function unsaved() {
    if (!autosaveOn()) return !!E && E.ctx !== 'triage' && isDirty();
    return [...CHAINS.values()].some((c) => c.failed)
      || (!!E && ((E.ctx === 'note' && E.f.status !== E.baseP.status) || (E.ctx === 'new' && isDirty())));
  }
  window.addEventListener('beforeunload', (e) => { if (unsaved()) { e.preventDefault(); e.returnValue = ''; } });
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') flushOpen(true); });
  window.addEventListener('pagehide', flushPage);

  /* -------------------------------------------------------------- boot -- */
  loadSettings().then(router);
})();
