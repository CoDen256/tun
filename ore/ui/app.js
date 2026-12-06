"use strict";
/* =======================================================================
   Øre — the CALST listening and pronunciation trainer (ore-calst-clone).
   This file IS the accepted mockup's script (mockups/ore-mockup.html),
   implemented 1-1: every renderer, interaction, animation and key binding
   is the mockup's. What changed is only where the data comes from —
     IDX / LAC   GET api/v1/catalogue (derived by ore-backend at boot)
     AUDIO       GET api/v1/exercises/<id>/takes, bytes from audio/<sha>.mp3
     acc, weak…  GET api/v1/progress (computed from the answers table)
     settings    GET/PUT api/v1/settings (one row, shared by every device)
   — and that answers are POSTed to api/v1/answers as they are given.
   Every URL is relative, so the page works at /ore/ and at / alike.
   ======================================================================= */
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const DIAL = ['Oslo','Trondheim','Stavanger','Malm','Bergen','Sandnessjøen','Elverum','Tromsø'];
const VOICE = { Oslo:'male', Trondheim:'male', Bergen:'male', 'Sandnessjøen':'male', Stavanger:'female', Malm:'female', Elverum:'female', 'Tromsø':'female' };
const S = { dev:'desk', theme:'system', dialect:'Oslo', mixed:false, len:10, autoplay:true, view:'home', ex:null, sel:'iː', tile:null, sheetOpen:false, open:{9:true}, ptab:'weak', wfilter:'all', idvar:'pair', fresh:false, dbDown:false };
/* the catalogue and the operator's results, filled by boot() */
let IDX = [], LAC = [], PROG = null, BYID = {};
const AUDIO = {}, TAKES_LOADED = {};
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function hsh(n) { n = Math.imul(n ^ 0x9e3779b9, 0x85ebca6b); n ^= n >>> 13; n = Math.imul(n, 0xc2b2ae35); n ^= n >>> 16; return (n >>> 0) / 4294967296; }
function strh(s) { let h = 7; for (const c of s) h = Math.imul(h ^ c.codePointAt(0), 16777619); return hsh(h); }
const shuffle = a => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const pick = a => a[Math.floor(Math.random() * a.length)];
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- derived data ---------- */
const VOWELS = ['iː','ɪ','yː','ʏ','ʉː','ʉ','uː','ʊ','eː','e̞','øː','œ','ə','oː','ɒ̝','æː','æ','ɑː','ɑ'];
const DIPHS = ['æi','æʉ','øy','ɑi','ɔy'];
let OWN = new Set();
const byTitle = (t, L) => IDX.find(e => e.t === t && (!L || e.L === L));
const TP = {};
/* Run once the catalogue has arrived: the mockup computed these at load. */
function deriveData() {
  OWN = new Set(IDX.filter(e => e.g).map(e => e.g));
  BYID = {}; IDX.forEach(e => { BYID[e.id] = e; });
  (() => { const seen = {}; IDX.forEach(e => { const k = e.L + '|' + e.t; seen[k] = (seen[k] || 0) + 1; if (seen[k] > 1) e.dup = seen[k]; }); })();
  IDX.forEach(e => (e.w || []).forEach(w => { if (w[1] !== undefined && !(w[0] in TP)) TP[w[0]] = [w[1], w[2] || '']; }));
  LAC.forEach(g => { g.a.forEach(a => { if (a.take) AUDIO[aKey(a)] = [a.take]; }); g.q.forEach(q => { if (q.take) AUDIO[q.t] = [q.take]; }); });
  applyProgress();
}
/* Accuracy, tries, trend and best rounds come from the server's answers
   table (api/v1/progress); with the database down there is nothing to show,
   so every exercise reads as unpractised. */
function applyProgress() {
  const P = PROG && PROG.ex || {};
  S.fresh = !PROG || !PROG.total;
  /* acc0 = ACCURACY (answers table); acc = PROGRESS for the current dialect
     or All, set by recalc() (ore-progress-per-dialect, as in its mockup) */
  IDX.forEach(e => { const p = P[e.id]; e.acc0 = p ? p.acc : null; e.tries = p ? p.tries : 0; e.trend = p ? p.trend : []; e.best = p ? p.best : {}; });
  buildWeak();
  recalc();
}
const avg = xs => { const p = xs.filter(e => typeof e.acc === 'number'); return p.length ? Math.round(p.reduce((s, e) => s + e.acc, 0) / p.length) : (xs.length && xs.every(e => e.acc === 'na') ? 'na' : null); };
const contrastsOf = s => IDX.filter(e => e.a === s || e.b === s || e.g === s);
const soundAcc = s => S.mixed ? soundPctAll(s) : soundPctD(s, S.dialect);
/* the weak dot still comes from ACCURACY */
const soundAcc0 = s => { const xs = contrastsOf(s).filter(e => e.acc0 !== null && e.acc0 !== undefined && !S.fresh); return xs.length ? Math.round(xs.reduce((a, e) => a + e.acc0, 0) / xs.length) : null; };
const WEAK_T = 66;
function acc(a) { return a === 'na' ? `<span class="acc na" title="no recordings">N/A</span>` : a === null || a === undefined ? `<span class="acc new">new</span>` : `<span class="acc"><span class="mt"><i style="width:${a}%"></i></span>${a}%</span>`; }
const isSeg = e => e.k === 'v' || e.k === 'c';
function exName(e) {
  if (isSeg(e)) return `${esc(e.a)}<span class="vs">vs</span>${esc(e.b)}${e.pos ? `<span class="tag">${e.pos}</span>` : ''}${e.dup ? `<span class="tag">set ${e.dup}</span>` : ''}`;
  if (e.k === 'cl') return esc(e.t.replace(' or ', ' / '));
  return esc(e.t);
}
const exPlain = e => isSeg(e) ? `${e.a} vs ${e.b}${e.pos ? ' · ' + e.pos : ''}` : e.k === 'cl' ? e.t.replace(' or ', ' / ') : e.t;
const KIND = { v:'Vowel contrast', c:'Consonant contrast', cl:'Sound cluster', wa:'Word accent', st:'Stress', in:'Intonation' };
const KINDS = { v:'Vowel contrasts', c:'Consonant contrasts', cl:'Sound clusters', wa:'Word accent', st:'Stress', in:'Intonation' };
const LEVEL = L => L <= 12 ? 'Beginner' : L <= 19 ? 'Intermediate' : 'Advanced';

/* ---------- icons ---------- */
const I = {
  play: '<svg viewBox="0 0 12 12"><path d="M2.6 1.3v9.4L10.5 6z" fill="currentColor"/></svg>',
  big: '<svg viewBox="0 0 24 24"><path d="M6.5 4v16L20 12z" fill="currentColor" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>',
  x: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4-4"/></svg>',
  back: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 6l-6 6 6 6"/></svg>',
  chev: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9.5 6l6 6-6 6"/></svg>',
  replay: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12a8 8 0 108-8 8.5 8.5 0 00-6 2.5L4 8"/><path d="M4 3.5V8h4.5"/></svg>',
  info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.5v.5"/></svg>',
  warn: '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 18l9-14 9 14z"/><path d="M12 10v3.5M12 16v.3"/></svg>',
  identify: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 9.5c1.2 1.5 1.2 3.5 0 5M6.8 7.5c2.3 2.8 2.3 6.2 0 9"/><rect x="11.5" y="4.5" width="9" height="6.5" rx="2"/><rect x="11.5" y="13" width="9" height="6.5" rx="2"/></svg>',
  axb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><rect x="2.5" y="7" width="5" height="10" rx="2"/><rect x="9.5" y="7" width="5" height="10" rx="2" stroke-dasharray="2.5 2.5"/><rect x="16.5" y="7" width="5" height="10" rx="2"/></svg>',
  write: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg>',
  tone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"><path d="M2.5 8.5c3 0 4.2 7.5 8.3 7.5S16 7 21.5 7"/><circle cx="7" cy="12.6" r="1.6" fill="currentColor" stroke="none"/></svg>',
  record: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0013 0M12 17.5V21"/></svg>',
  speaker: '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 010 6M18.3 6.5a7.5 7.5 0 010 11"/></svg>',
  focus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="2" y="9" width="5" height="6" rx="1.6"/><rect x="9" y="7.5" width="7" height="9" rx="2" fill="currentColor" fill-opacity=".25"/><rect x="18" y="9" width="4" height="6" rx="1.6"/></svg>',
  focusq: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5h16v10H10l-4 3.5v-3.5H4z"/><path d="M10 9a2 2 0 113 1.7c-.6.4-1 .8-1 1.5M12 14.2v.1"/></svg>',
  bolt: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 3L5 13.5h6L10 21l8-10.5h-6z"/></svg>',
};

/* ---------- audio: WebAudio so we can draw a live waveform ---------- */
const hasAudio = w => !!(AUDIO[w] && AUDIO[w].length);
/* One exercise's takes, by word: [{d, sex, f, u}], u = audio/<sha256>.mp3.
   Fetched when its page or drill opens and merged into AUDIO by word. */
async function ensureTakes(ids) {
  const want = [...new Set(ids)].filter(id => id && !TAKES_LOADED[id] && BYID[id] && BYID[id].k !== 'in');
  await Promise.all(want.map(async id => {
    try {
      const r = await fetch(`api/v1/exercises/${encodeURIComponent(id)}/takes`, { credentials: 'same-origin' });
      if (!r.ok) return;
      const t = await r.json();
      Object.entries(t).forEach(([w, ts]) => { const cur = AUDIO[w] || (AUDIO[w] = []); ts.forEach(x => { if (!cur.some(y => y.u === x.u)) cur.push(x); }); });
      TAKES_LOADED[id] = true;
    } catch (e) { console.warn('Øre: takes for', id, e); }
  }));
}
let AC = null, AN = null, SRC = null, EL = null, playingEl = null, vizRAF = 0, WA_OK = true;
const BUF = {}, BYTES = {}, URLS = {};
/* The mockup could not fetch() (artifact sandbox) and decoded base64. Here
   the bytes come from ore-backend; the rest is the same: WebAudio decodes
   them (for the live waveform), a Blob-URL <audio> element is the fallback. */
function actx() {
  if (!WA_OK) return null;
  try {
    if (!AC) { const C = window.AudioContext || window.webkitAudioContext; if (!C) { WA_OK = false; return null; } AC = new C(); AN = AC.createAnalyser(); AN.fftSize = 256; AN.smoothingTimeConstant = .55; AN.connect(AC.destination); }
    if (AC.state === 'suspended') AC.resume();
    return AC;
  } catch (e) { WA_OK = false; return null; }
}
['pointerdown', 'keydown', 'touchstart'].forEach(ev => document.addEventListener(ev, () => actx(), { capture: true, passive: true }));
function bytesOf(t) {
  if (!BYTES[t.u]) BYTES[t.u] = fetch(t.u, { credentials: 'same-origin' }).then(r => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.arrayBuffer();
  }).then(b => new Uint8Array(b)).catch(e => { delete BYTES[t.u]; throw e; });
  return BYTES[t.u];
}
function decode(t) {
  if (BUF[t.u]) return Promise.resolve(BUF[t.u]);
  return bytesOf(t).then(u8 => {
    const c = actx(); if (!c) throw new Error('WebAudio unavailable');
    const ab = u8.slice().buffer;
    return new Promise((res, rej) => { try { const p = c.decodeAudioData(ab, res, rej); if (p && p.then) p.then(res, rej); } catch (e) { rej(e); } });
  }).then(b => { if (!b || !b.length) throw new Error('empty buffer'); return (BUF[t.u] = b); });
}
function playViaElement(t) {
  return bytesOf(t).then(u8 => new Promise((res, rej) => {
    let a;
    try { URLS[t.u] = URLS[t.u] || URL.createObjectURL(new Blob([u8], { type: 'audio/mpeg' })); a = new Audio(URLS[t.u]); } catch (e) { return rej(e); }
    EL = a; a.onended = () => res(); a.onerror = () => rej(new Error('media element could not play'));
    const p = a.play(); if (p && p.catch) p.catch(rej);
  }));
}
function stopAudio() {
  if (SRC) { SRC.onended = null; try { SRC.stop(); } catch (e) {} SRC = null; }
  if (EL) { EL.onended = null; EL.onerror = null; try { EL.pause(); } catch (e) {} EL = null; }
  if (playingEl) { playingEl.classList.remove('playing', 'loading'); playingEl = null; }
  S.playing = false;
}
let playSeq = 0;
function playTake(take, el, auto) {
  return new Promise(async res => {
    stopAudio(); if (!take) { audioFailed({ f: '—' }, new Error('no take'), false); return res(); }
    const my = ++playSeq;
    const done = () => { if (el) el.classList.remove('playing', 'loading'); if (playingEl === el) playingEl = null; if (my === playSeq) S.playing = false; res(); };
    if (el) { el.classList.add('loading'); playingEl = el; }
    let buf = null, err = null;
    try { buf = await decode(take); } catch (e) { err = e; }
    if (my !== playSeq) return res();
    if (buf && AC.state !== 'running') { try { await AC.resume(); } catch (e) {} }
    if (el) { el.classList.remove('loading'); el.classList.add('playing'); }
    S.playing = true;
    if (buf && AC.state === 'running') {
      const src = AC.createBufferSource(); src.buffer = buf; src.connect(AN); SRC = src; startViz();
      src.onended = () => { if (SRC === src) SRC = null; done(); };
      src.start(); return;
    }
    try { await playViaElement(take); done(); }
    catch (e2) { done(); audioFailed(take, buf ? e2 : (err || e2), auto && !!buf); }
  });
}
function takeFor(word, avoid) {
  const all = AUDIO[word] || [];
  if (!all.length) return null;
  if (S.mixed) { const pool = all.filter(t => !avoid || t.u !== avoid.u); return Object.assign({}, pick(pool.length ? pool : all), { fb: false }); }
  let c = all.filter(t => t.d === S.dialect), fb = false;
  if (!c.length) { c = all.filter(t => t.d === 'Oslo'); fb = true; }
  if (!c.length) c = all;
  const pool = c.filter(t => !avoid || t.u !== avoid.u);
  return Object.assign({}, pick(pool.length ? pool : c), { fb });
}
function playWord(word, el) {
  const t = takeFor(word);
  if (!t) { toast(`<span class="w">${esc(word)}</span> · no take`); return Promise.resolve(); }
  return playTake(t, el);
}
/* live waveform: mirrored bars from the analyser, idles as a calm dotted line */
function startViz() {
  const cv = $('#viz'); if (!cv || vizRAF) return;
  const g = cv.getContext('2d'), dpr = window.devicePixelRatio || 1;
  cv.width = cv.clientWidth * dpr; cv.height = cv.clientHeight * dpr;
  const data = new Uint8Array(AN ? AN.frequencyBinCount : 64);
  const col = getComputedStyle(cv).getPropertyValue('--accent').trim() || '#5046e5';
  const N = 36; let lv = new Array(N).fill(0);
  const draw = () => {
    if (!document.body.contains(cv)) { vizRAF = 0; return; }
    if (AN && S.playing) AN.getByteFrequencyData(data); else data.fill(0);
    g.clearRect(0, 0, cv.width, cv.height);
    const W = cv.width, H = cv.height, bw = W / N;
    let any = 0;
    for (let i = 0; i < N; i++) {
      const k = Math.abs(i - (N - 1) / 2) / ((N - 1) / 2);              // 0 centre .. 1 edge
      const bin = Math.floor(2 + k * 40);
      const target = (data[bin] || 0) / 255 * (1 - k * .55);
      lv[i] = RM ? target : lv[i] + (target - lv[i]) * .35;
      any += lv[i];
      const h = Math.max(2.5 * dpr, lv[i] * H * .95);
      g.fillStyle = col; g.globalAlpha = .35 + lv[i] * .65;
      const x = i * bw + bw * .3, w = bw * .4, y = (H - h) / 2;
      g.beginPath(); g.roundRect ? g.roundRect(x, y, w, h, w / 2) : g.rect(x, y, w, h); g.fill();
    }
    if (!S.playing && any < .02) { vizRAF = 0; return; }
    vizRAF = requestAnimationFrame(draw);
  };
  vizRAF = requestAnimationFrame(draw);
}
function idleViz() { const cv = $('#viz'); if (!cv) return; vizRAF = 0; S.playing = false; startViz(); }

/* ---------- svg helpers ---------- */
function ring(pct, size = 58, stroke = 6, label, color = 'var(--accent)', track = 'var(--track)', txt = 'var(--text)') {
  if (label === undefined && pct === 'na') label = 'N/A';
  if (typeof pct !== 'number') pct = null;
  const r = (size - stroke) / 2, c = 2 * Math.PI * r;
  return `<svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" style="display:block"><circle cx="${size/2}" cy="${size/2}" r="${r}" fill="none" stroke="${track}" stroke-width="${stroke}"/>
  <circle cx="${size/2}" cy="${size/2}" r="${r}" fill="none" stroke="${color}" stroke-width="${stroke}" stroke-linecap="round" stroke-dasharray="${(pct || 0) / 100 * c} ${c}" transform="rotate(-90 ${size/2} ${size/2})" style="transition:stroke-dasharray .8s var(--ease)"/>
  <text x="50%" y="50%" text-anchor="middle" dominant-baseline="central" font-family="Inter, sans-serif" font-size="${size * .25}" font-weight="600" fill="${txt}" style="font-variant-numeric:tabular-nums">${label !== undefined ? label : (pct === null ? '–' : pct + '%')}</text></svg>`;
}
/* the mockup drew a seeded random walk; this draws the real round scores
   (api/v1/progress trend) with the same geometry and style */
function spark(trend) {
  let pts = (trend || []).filter(v => v !== null && v !== undefined);
  if (!pts.length) pts = [0];
  if (pts.length === 1) pts = [pts[0], pts[0]];
  const n = pts.length;
  const W = 120, H = 40, xs = i => 4 + i * (W - 8) / (n - 1), ys = v => H - 5 - (Math.max(30, Math.min(100, v)) - 30) / 70 * (H - 10);
  const P = pts.map((v, i) => [xs(i), ys(v)]);
  const d = smoothPath(P);
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" style="display:block"><defs><linearGradient id="spk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--accent)" stop-opacity=".22"/><stop offset="1" stop-color="var(--accent)" stop-opacity="0"/></linearGradient></defs><path d="${d} L${W - 4} ${H} L4 ${H}Z" fill="url(#spk)"/><path d="${d}" fill="none" stroke="var(--accent)" stroke-width="1.8" stroke-linecap="round"/><circle cx="${xs(n - 1)}" cy="${ys(pts[n - 1])}" r="3.2" fill="var(--surface)" stroke="var(--accent)" stroke-width="2"/></svg>`;
}
function wave(seed, bars = 72, H = 70, color = 'var(--accent)', fill = 1) {
  let s = ''; const W = 400, bw = W / bars;
  for (let i = 0; i < bars; i++) {
    const t = i / bars, env = Math.sin(Math.PI * Math.min(1, Math.max(0, (t - .06) / .82))) ** .65;
    const a = t > fill ? 0 : env * (.3 + .7 * hsh(seed * 97 + i));
    const h = Math.max(2, a * H);
    s += `<rect x="${(i * bw + bw * .22).toFixed(1)}" y="${((H - h) / 2).toFixed(1)}" width="${(bw * .56).toFixed(1)}" height="${h.toFixed(1)}" rx="${(bw * .28).toFixed(1)}" fill="${color}" opacity="${t > fill ? 0 : .9}"/>`;
  }
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${s}</svg>`;
}

/* wave() with real levels (0..1): the same bars, drawn from a decoded take
   or from the live microphone */
function waveFrom(levels, bars = 72, H = 70, color = 'var(--accent)', fill = 1) {
  let s = ''; const W = 400, bw = W / bars, n = levels.length;
  for (let i = 0; i < bars; i++) {
    const t = i / bars, a = t > fill || !n ? 0 : levels[Math.min(n - 1, Math.floor(t / Math.max(fill, 1e-6) * n))] || 0;
    const h = Math.max(2, a * H);
    s += `<rect x="${(i * bw + bw * .22).toFixed(1)}" y="${((H - h) / 2).toFixed(1)}" width="${(bw * .56).toFixed(1)}" height="${h.toFixed(1)}" rx="${(bw * .28).toFixed(1)}" fill="${color}" opacity="${t > fill ? 0 : .9}"/>`;
  }
  return `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${s}</svg>`;
}
function peaks(buf, n = 72) {
  const d = buf.getChannelData(0), step = Math.max(1, Math.floor(d.length / n)), out = [];
  for (let i = 0; i < n; i++) { let m = 0; for (let j = i * step; j < Math.min(d.length, (i + 1) * step); j++) { const v = Math.abs(d[j]); if (v > m) m = v; } out.push(m); }
  const mx = Math.max(...out, 1e-6); return out.map(v => Math.pow(v / mx, .8));
}

/* ---------- contour drawing (from tonePattern / stressPattern) ---------- */
function syllabify(word) {
  const w = word.replace(/\s*\+\s*/g, '·'), V = 'aeiouyæøåéèô', chars = [...w], out = []; let cur = '';
  for (let i = 0; i < chars.length; i++) {
    const c = chars[i]; cur += c;
    if (c === '·') { out.push(cur.slice(0, -1)); cur = ''; continue; }
    if (V.includes(c.toLowerCase()) && !V.includes((chars[i + 1] || '').toLowerCase())) {
      let j = i + 1, cons = '';
      while (j < chars.length && !V.includes(chars[j].toLowerCase()) && chars[j] !== '·') { cons += chars[j]; j++; }
      if (j < chars.length && chars[j] !== '·') { const keep = cons.length <= 1 ? '' : cons.slice(0, cons.length - 1); cur += keep; out.push(cur); cur = ''; i += keep.length; }
    }
  }
  if (cur) out.push(cur);
  return out.filter(Boolean);
}
/* pitch targets per CALST tone token, per syllable: [start, end] on 0..1 */
const TOK = { L:[.30,.18], l:[.20,.30], F:[.86,.34], Fh1:[.86,.34], fh2:[.30,.52], r:[null,.80], m:[.50,.48], s:[.45,.45] };
function contourPts(tp, sp, mode) {
  const st = (sp || '').split(/\s+/).filter(Boolean), tt = (tp || '').split(/\s+/).filter(Boolean);
  const n = Math.max(st.length, tt.length, 1), segs = [];
  for (let i = 0; i < n; i++) {
    if (mode === 'stress' || !tp) { const k = st[i] || 'u'; segs.push(k === 'm' ? [.55, .86, .5] : k === 's' ? [.48, .56, .46] : [.34, .30, .28]); }
    else { let [a, b] = TOK[tt[i] || 'r'] || TOK.m; if (a === null) a = i ? segs[i - 1][2] : .4; segs.push([a, (a + b) / 2, b]); }
  }
  return { segs, st, n };
}
function smoothPath(P) {
  if (P.length < 2) return '';
  let d = `M${P[0][0].toFixed(1)} ${P[0][1].toFixed(1)}`;
  for (let i = 0; i < P.length - 1; i++) {
    const p0 = P[i - 1] || P[i], p1 = P[i], p2 = P[i + 1], p3 = P[i + 2] || p2, k = 6;
    d += ` C${(p1[0] + (p2[0] - p0[0]) / k).toFixed(1)} ${(p1[1] + (p2[1] - p0[1]) / k).toFixed(1)} ${(p2[0] - (p3[0] - p1[0]) / k).toFixed(1)} ${(p2[1] - (p3[1] - p1[1]) / k).toFixed(1)} ${p2[0].toFixed(1)} ${p2[1].toFixed(1)}`;
  }
  return d;
}
let gid = 0;
function contour(tp, sp, o = {}) {
  const W = o.w || 240, H = o.h || 104, px = o.px !== undefined ? o.px : 16, top = 10, bot = o.labels ? 26 : 8;
  const { segs, st, n } = contourPts(tp, sp, o.mode);
  const sw = (W - 2 * px) / n, y = v => top + (1 - v) * (H - top - bot);
  const P = []; segs.forEach((s, i) => { const x0 = px + i * sw; P.push([x0 + sw * .14, y(s[0])], [x0 + sw * .5, y(s[1])], [x0 + sw * .86, y(s[2])]); });
  const id = 'c' + (++gid), col = o.color || 'var(--accent)', d = smoothPath(P);
  let grid = '';
  for (let i = 1; i < n; i++) grid += `<line x1="${px + i * sw}" x2="${px + i * sw}" y1="${top}" y2="${H - bot}" stroke="var(--line-strong)" stroke-dasharray="1 4" stroke-linecap="round"/>`;
  let dots = ''; const syl = o.labels ? syllabify(o.word || '') : [];
  segs.forEach((s, i) => {
    const k = st[i] || 'u', r = k === 'm' ? 5.5 : k === 's' ? 4 : 3, cx = px + i * sw + sw * .5;
    dots += `<circle cx="${cx}" cy="${y(s[1])}" r="${r}" fill="${k === 'u' ? 'var(--surface)' : col}" stroke="${col}" stroke-width="2"/>`;
    if (o.labels) dots += `<text x="${cx}" y="${H - 7}" text-anchor="middle" font-family="Gentium Book Plus, Georgia, serif" font-size="15" font-weight="${k === 'm' ? 700 : 400}" fill="${o.word ? (k === 'm' ? 'var(--text)' : 'var(--muted)') : 'var(--faint)'}">${esc(o.word ? (syl[i] !== undefined ? syl[i] : '') : (k === 'm' ? '●' : '·'))}</text>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}" ${o.stretch === false ? '' : 'preserveAspectRatio="none"'} aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".2"/><stop offset="1" stop-color="${col}" stop-opacity="0"/></linearGradient></defs>${grid}
    ${o.area === false ? '' : `<path d="${d} L${P[P.length - 1][0]} ${H - bot} L${P[0][0]} ${H - bot}Z" fill="url(#${id})"/>`}<path d="${d}" fill="none" stroke="${col}" stroke-width="${o.sw || 3}" stroke-linecap="round" stroke-linejoin="round"/>${dots}</svg>`;
}
const isT1 = tp => /^(L|m L)/.test(tp || '');
const toneLabel = tp => !tp ? '—' : isT1(tp) ? 'Tone 1 · low, then up' : 'Tone 2 · fall, then up';
const stressLabel = sp => { const i = (sp || '').split(' ').indexOf('m'); return `Stress on ${['1st','2nd','3rd'][i] || '?'} syllable`; };

/* ---------- toast ---------- */
let toastT;
function toast(msg) { $$('.toast').forEach(t => t.remove()); const t = document.createElement('div'); t.className = 'toast'; t.innerHTML = msg; $('#device').appendChild(t); clearTimeout(toastT); toastT = setTimeout(() => t.remove(), 3400); }

/* =======================================================================
   PROGRESS ENGINE — per dialect (ore-progress-per-dialect; its mockup's
   engine, on real data). cell = (item, mode, dialect); its value is the BEST
   streak (longest run of correct, cap 3) after the item's reset; done = 3. CELLS is the server's sparse
   cell map (api/v1/mastery); `av` (catalogue) says which dialects have
   recordings of an item — the rest are N/A, never counted.
   ======================================================================= */
const DAB = { Oslo:'Osl', Trondheim:'Trd', Stavanger:'Stv', Malm:'Mal', Bergen:'Brg', 'Sandnessjøen':'Snd', Elverum:'Elv', 'Tromsø':'Trm' };
const PM = e => e.k === 'in' ? ['focus', 'focusq'] : e.k === 'wa' || e.k === 'st' ? ['axb', 'identify', 'write', 'tone'] : ['axb', 'identify', 'write'];
/* items: the pairs; a word of a classification set; an intonation group */
const itemsOf = e => e.k === 'in' ? LAC.map(g => g.a.map(a => a.w)) : (e.ik || []).map(k => k.split('|'));
const itemLabel = (e, pi) => e.k === 'in' ? LAC[pi].a[0].t : itemsOf(e)[pi].join(' / ');
let CELLS = {}, MEMO = new Map();
function bump() { MEMO.clear(); }
const memo = (k, f) => { if (MEMO.has(k)) return MEMO.get(k); const v = f(); MEMO.set(k, v); return v; };
function availD(e, pi) { const m = (e.av || [])[pi] || 0; return DIAL.map((d, k) => !!(m & (1 << k))); }
function cell(e, pi, m, d) {
  const key = (e.ik || [])[pi], c = ((((CELLS[e.id] || {})[key] || {})[m] || {})[d]) || {};
  return { s: Math.min(3, c.s || 0), r: c.r || 0, h: c.h || [] };   /* s = BEST streak, never drops */
}
/* Every level is an EXACT fraction of best-streak credit ('na' = no recordings), rounded
   ONCE by pctOf — Math.round, the same half-up rounding as mastery.py — and
   100 only when everything underneath is done (else at most 99). Type % is
   the mean over every recorded pair of the type, not the mean of exercise %
   (ore-progress-per-dialect fix round; the server's Rollup is the twin). */
const fmean = v => { const x = v.filter(n => n !== 'na'); return x.length ? x.reduce((a, b) => a + b, 0) / x.length : 'na'; };
const pctOf = f => f === 'na' ? 'na' : f >= 1 - 1e-9 ? 100 : Math.min(99, Math.round(f * 100));
const mean = v => { const x = v.filter(n => n !== 'na'); return x.length ? Math.round(x.reduce((a, b) => a + b, 0) / x.length) : 'na'; };
const pairF = (e, pi, d) => memo('pf' + e.i + '|' + pi + '|' + d, () => { if (!availD(e, pi)[DIAL.indexOf(d)]) return 'na'; const ms = PM(e); return ms.reduce((n, m) => n + cell(e, pi, m, d).s, 0) / (3 * ms.length); });
const exF = (e, d) => memo('ef' + e.i + '|' + d, () => fmean(itemsOf(e).map((p, pi) => pairF(e, pi, d))));
const soundF = (s, d) => memo('sf' + s + '|' + d, () => fmean(contrastsOf(s).flatMap(e => itemsOf(e).map((p, pi) => pairF(e, pi, d)))));
const kindF = (k, d) => memo('kf' + k + '|' + d, () => fmean(IDX.filter(e => e.k === k).flatMap(e => itemsOf(e).map((p, pi) => pairF(e, pi, d)))));
const dialectF = d => memo('df' + d, () => fmean(['v', 'c', 'cl', 'wa', 'st', 'in'].map(k => kindF(k, d))));
function pairPct(e, pi, d) { return pctOf(pairF(e, pi, d)); }
const pairPctAll = (e, pi) => pctOf(fmean(DIAL.map(d => pairF(e, pi, d))));
const pairPctCur = (e, pi) => S.mixed ? pairPctAll(e, pi) : pairPct(e, pi, S.dialect);
const exPctD = (e, d) => pctOf(exF(e, d));
const exPctAll = e => pctOf(fmean(DIAL.map(d => exF(e, d))));
const soundPctD = (s, d) => pctOf(soundF(s, d));
const soundPctAll = s => pctOf(fmean(DIAL.map(d => soundF(s, d))));
const kindPctD = (k, d) => pctOf(kindF(k, d));
const kindPctAll = k => pctOf(fmean(DIAL.map(d => kindF(k, d))));
const dialectPct = d => pctOf(dialectF(d));
const allPct = () => pctOf(fmean(DIAL.map(dialectF)));
function recalc() { IDX.forEach(e => { e.acc = S.mixed ? exPctAll(e) : exPctD(e, S.dialect); }); }
/* an answer counts for the dialect whose take was PLAYED; mirrored locally
   so the page follows at once (the server is the record) */
function credit(it, mode, ok, d) {
  const e = it.ex; if (!e || it.pi === undefined || it.pi < 0 || !PM(e).includes(mode) || !d) return;
  const key = (e.ik || [])[it.pi]; if (key === undefined) return;
  const was = cell(e, it.pi, mode, d).s;
  const byK = (CELLS[e.id] = CELLS[e.id] || {}), byM = (byK[key] = byK[key] || {}), byD = (byM[mode] = byM[mode] || {});
  const c = (byD[d] = byD[d] || { s: 0, r: 0, h: [] });
  c.r = ok ? c.r + 1 : 0; c.s = Math.min(3, Math.max(c.s, c.r)); c.h.push(ok ? 1 : 0); if (c.h.length > 8) c.h.shift();
  const now = cell(e, it.pi, mode, d).s;
  if (was < 3 && now >= 3 && D) (D.newDone = D.newDone || []).push({ e, pi: it.pi, mode, d });
  bump();
}
async function loadCells() {
  try { const r = await fetch('api/v1/mastery', { credentials: 'same-origin' }); if (r.ok) { CELLS = (await r.json()).cells || {}; bump(); } } catch (e) { /* no database: no cells */ }
}
/* 8-segment dialect strip: done / partial / none / N/A */
function dstrip(vals, cls = '') {
  return `<span class="dstrip ${cls}">${vals.map((v, k) => `<i class="${v === 'na' ? 'na' : v >= 100 ? 'done' : v > 0 ? 'part' : ''}" style="--p:${v === 'na' ? 0 : v}%" title="${DIAL[k]} · ${v === 'na' ? 'N/A' : v + '%'}"></i>`).join('')}</span>`;
}
function dialMatrix(e, pi) {
  const av = availD(e, pi), ms = PM(e);
  return `<div class="dmx" style="grid-template-columns:28px repeat(8, minmax(0, 1fr))"><span></span>${DIAL.map((d, k) => `<span class="h ${av[k] ? '' : 'na'}" title="${d}">${DAB[d]}</span>`).join('')}
    ${ms.map(m => `<span class="h mi3" title="${MODES[m].name}">${I[MODES[m].icon]}</span>` + DIAL.map((d, k) => { if (!av[k]) return `<span class="c na" title="${d} · N/A"></span>`; const c = cell(e, pi, m, d); return `<span class="c ${c.s >= 3 ? 'done' : ''}" title="${d} · ${MODES[m].name} · ${Math.min(3, c.s)}/3">${c.s >= 3 ? '✓' : c.s ? c.s : ''}</span>`; }).join('')).join('')}</div>`;
}

/* =======================================================================
   PATH (ore-learning-path) — the next 10 steps of the curriculum, computed
   by ore-backend (api/v1/path) from progress alone; nothing is stored here.
   A step = (exercise, mode, level). The Next up banner is row 1.
   ======================================================================= */
let PATH = null, PATH_RENDER = false;
const pathDialect = () => S.mixed ? 'all' : S.dialect;
const pathFresh = () => !!PATH && PATH.dialect === pathDialect();
async function loadPath() {
  const want = pathDialect();
  try {
    const r = await fetch(`api/v1/path?dialect=${encodeURIComponent(want)}`, { credentials: 'same-origin' });
    if (!r.ok) return;
    const j = await r.json(); if (pathDialect() !== want) return;
    PATH = j;
    if (S.view === 'path' || S.view === 'home') { const sc = $('#scroller').scrollTop; PATH_RENDER = true; try { go(S.view, { keepScroll: true }); } finally { PATH_RENDER = false; } $('#scroller').scrollTop = sc; }
  } catch (e) { /* no database: no path */ }
}
const TYPE_NAME = { v: 'Vowels', c: 'Consonants', cl: 'Clusters', wa: 'Word accent', st: 'Stress', in: 'Intonation' };
const stepE = st => BYID[st.ex];
function lvlDots(l) { return `<span class="lvl">${[1, 2, 3].map(i => `<i class="${i < l ? 'got' : i === l ? 'target' : ''}"></i>`).join('')}<b>${l}/3</b></span>`; }
function stepCount(st) { return st.mode === 'record' ? `<span class="num faint">ready</span>` : `<span class="num"><b>${st.pairsDone}</b> / ${st.pairsTotal} pairs</span><span class="bar"><i style="width:${st.pairsTotal ? st.pairsDone / st.pairsTotal * 100 : 0}%"></i></span>`; }
function stepRow(st, k) {
  const e = stepE(st); if (!e) return '';
  return `<div class="step ${k === 0 ? 'first' : ''}"><span class="n">${k + 1}</span>
    <div class="ex"><span class="ty">${TYPE_NAME[e.k] || ''}${st.mixed ? '<span class="mix">MIXED</span>' : ''}</span><span class="t">${esc(exPlain(e))}</span></div>
    <div class="metaRow"><span class="mode">${MODES[st.mode].name}</span>${lvlDots(st.level || 3)}</div>
    <div class="cnt">${stepCount(st)}</div>
    <button class="btn ${k === 0 ? 'primary' : ''}" data-step="${k}">Start</button></div>`;
}
function pathView() {
  if (!pathFresh()) return `<div class="wrap narrow"><div class="path-h"><h1>Path</h1></div><div class="path-foot">…</div></div>`;
  const where = S.mixed ? 'All dialects · each step is a mixed round' : S.dialect;
  if (!PATH.steps.length) return `<div class="wrap narrow"><div class="path-h"><h1>Path</h1><span class="sub">${esc(where)}</span></div><div class="card path-empty"><b>Path complete</b>Every exercise recorded in ${S.mixed ? 'any dialect' : esc(S.dialect)} is at 3/3 and recorded. Switch dialect for more.</div></div>`;
  return `<div class="wrap narrow"><div class="path-h"><h1>Path</h1><span class="sub">Next ${PATH.steps.length} steps · ${esc(where)}${S.mixed ? '' : ' · ' + PATH.remaining.toLocaleString('en').replace(/,/g, '\u2009') + ' left'}</span></div>
    <div class="path-list">${PATH.steps.map(stepRow).join('')}</div>
    <div class="path-foot">${S.mixed ? 'A step is done when every recorded dialect has reached the level.' : 'The order never changes while you follow it. Do anything else, and only the steps you complete disappear.'}</div></div>`;
}
function startStep(st) {
  const e = stepE(st); if (!e) return;
  if (st.mode === 'record') return startDrill(e.i, 'record');
  return startDrill(e.i, st.mode, { lesson: { level: st.level } });
}
/* Summary's "Next exercise": the path's current top step, re-fetched so the
   round just finished (already scored server-side) is reflected. */
async function nextExercise() { await loadPath(); if (pathFresh() && PATH.steps.length) startStep(PATH.steps[0]); else go('path'); }
function nextUpHTML() {
  const st = pathFresh() && PATH.steps[0], e = st && stepE(st); if (!e) return '';
  return `<div class="nextup"><div class="k"><span class="eyebrow">Next up</span><span class="t">${esc(exPlain(e))}</span>
    <span class="l"><span class="mode" style="height:24px">${MODES[st.mode].name}</span>${lvlDots(st.level || 3)}${st.mode === 'record' ? '' : `<span class="num"><b style="color:var(--text)">${st.pairsDone}</b> / ${st.pairsTotal} pairs</span>`}</span></div>
    <div class="act"><button class="btn ghost" data-pathgo>Path →</button><button class="btn primary lg" data-step="0">Start</button></div></div>`;
}

/* =======================================================================
   ROUTING
   ======================================================================= */
function go(view, opts = {}) {
  stopAudio(); clearInterval(window.__rec); recOn = false; if (REC && REC.rec.state !== 'inactive') REC.rec.stop(); closeCmdk(); setDrawer(false); closeMenu();
  if (view === 'detail' && !opts.keepScroll) S.pair = null;
  S.view = view; Object.assign(S, opts); recalc();
  const navKey = view === 'settings' ? 'settings' : view === 'progress' ? 'progress' : view === 'path' ? 'path' : 'home';
  $$('[data-nav]').forEach(b => b.setAttribute('aria-selected', b.dataset.nav === navKey));
  $('#device').classList.toggle('focus', view === 'drill');
  const m = $('#main');
  const html = view === 'home' ? homeA() : view === 'detail' ? detail(IDX[S.ex]) : view === 'drill' ? '<div class="drill" id="drill"></div>' : view === 'summary' ? summary() : view === 'progress' ? progress() : view === 'path' ? pathView() : view === 'settings' ? settings() : view === 'loading' ? loadingHTML() : '';
  m.innerHTML = `<div class="screen">${html}</div>`;
  bind(view);
  if (view === 'drill') renderItem();
  if (!opts.keepScroll) { $('#scroller').scrollTop = 0; if (S.dev === 'desk') window.scrollTo(0, 0); }
  updateVoice();
  if ((view === 'path' || view === 'home') && !PATH_RENDER) loadPath();
  if (view === 'detail') { const e = IDX[S.ex]; if (e && !TAKES_LOADED[e.id] && !TAKES_TRIED[e.id]) { TAKES_TRIED[e.id] = 1; ensureTakes([e.id]).then(() => { if (S.view === 'detail' && IDX[S.ex] === e) go('detail', { ex: e.i, keepScroll: true }); }); } }
}
const TAKES_TRIED = {};
function updateVoice() { $('#voice').classList.toggle('mixed', S.mixed); const p = IDX.length ? (S.mixed ? allPct() : dialectPct(S.dialect)) : 'na'; $('#voiceLbl').innerHTML = `${S.mixed ? 'All dialects' : S.dialect}<span class="vp">${p === 'na' ? '' : p + '%'}</span>`; }
/* ---------- popover menus (dialect switcher, pair actions) ---------- */
function closeMenu() { $$('.pmenu').forEach(m => m.remove()); }
function openMenu(anchor, html, align = 'right') {
  closeMenu();
  const m = document.createElement('div'); m.className = 'pmenu'; m.innerHTML = html; document.body.appendChild(m);
  const r = anchor.getBoundingClientRect(), w = m.offsetWidth;
  let x = align === 'right' ? r.right - w : r.left; x = Math.max(8, Math.min(innerWidth - w - 8, x));
  let y = r.bottom + 8; if (y + m.offsetHeight > innerHeight - 8) y = Math.max(8, r.top - m.offsetHeight - 8);
  m.style.left = x + 'px'; m.style.top = y + 'px';
  return m;
}
document.addEventListener('click', e => { if (!$('.pmenu')) return; if (!document.contains(e.target) || e.target.closest('.pmenu, [data-more], #voice')) return; closeMenu(); });
/* the top-bar dialect switcher: the same server-side settings as Settings (design §6) */
function setDialectChoice(v) {
  if (v === '*') S.mixed = true; else { S.mixed = false; S.dialect = v; }
  saveSetting(v === '*' ? { mixed: true } : { mixed: false, dialect: v }, v === '*' ? 'mixed' : 'dial');
}
function openDialectMenu() {
  const row = (key, label, sx, p, on) => `<button class="pm-row ${on ? 'on' : ''}" data-dsel="${key}"><span class="pm-l">${label}</span><span class="pm-sx">${sx}</span><span class="pm-p">${p === 'na' ? 'N/A' : p + '%'}</span><span class="pm-ck">${on ? '✓' : ''}</span></button>`;
  const m = openMenu($('#voice'), row('*', 'All dialects', '<i class="mixdot"></i>', allPct(), S.mixed) + '<div class="pm-sep"></div>' + DIAL.map(d => row(d, d, VOICE[d] === 'male' ? '♂' : '♀', dialectPct(d), !S.mixed && S.dialect === d)).join(''));
  m.classList.add('dmenu');
  $$('[data-dsel]', m).forEach(b => b.onclick = () => { const v = b.dataset.dsel; setDialectChoice(v); closeMenu(); const keep = S.sheetOpen ? { sel: S.sel, tile: S.tile, pair: S.pair } : null; go(S.view === 'drill' ? 'home' : S.view, { keepScroll: true }); if (keep && S.view === 'home') { S.sheetOpen = false; keep.tile ? selectTile(keep.tile) : selectSound(keep.sel); } else if (keep && S.view === 'detail' && keep.pair !== null && keep.pair !== undefined) selectPair(keep.pair); });
}

/* =======================================================================
   WEAK PAIRS (api/v1/progress: pairs ranked by miss rate)
   ======================================================================= */
let WEAK = [];
function buildWeak() {
  WEAK = ((PROG && PROG.weak) || []).map((w, k) => ({ e: BYID[w.ex], a: w.a, b: w.b, miss: w.miss, n: w.n, heard: w.heard, last: w.last || [], k })).filter(w => w.e);
}

/* =======================================================================
   COMMAND PALETTE (⌘K and /)
   ======================================================================= */
const FAM = { a:['ɑː','ɑ','ɑi'], e:['eː','e̞','ə','æi','æʉ'], i:['iː','ɪ'], o:['oː','ɒ̝','ɔy','uː','ʊ'], u:['ʉː','ʉ','uː','ʊ'], y:['yː','ʏ'], 'æ':['æː','æ','æi','æʉ'], 'ø':['øː','œ','øy'], 'å':['oː','ɒ̝'],
  p:['pʰ'], t:['t̪ʰ','ʈʰ'], k:['kʰ','ç'], d:['d̪','ɖ'], n:['n̪','ɳ','ŋ'], l:['l','ɭ'], r:['ɾ','ʈʰ','ɖ','ɳ','ɭ'], s:['s','ʃ'], sj:['ʃ'], skj:['ʃ'], kj:['ç'], ng:['ŋ'], rt:['ʈʰ'], rd:['ɖ'], rn:['ɳ'], rl:['ɭ'], h:['h'], v:['ʋ'], f:['f'], b:['b'], g:['ɡ'], j:['j'], m:['m'] };
let kbIdx = 0;
function openCmdk(prefill = '') {
  if ($('.cmdk')) return;
  setDrawer(false);
  const d = $('#device');
  d.insertAdjacentHTML('beforeend', `<div class="cmdk-scrim" id="cmdkScrim"></div><div class="cmdk" role="dialog" aria-label="Search"><div class="cmdk-in">${I.search}<input id="cq" placeholder="y · ʉː · kj · bil" autocomplete="off" spellcheck="false"><span class="kbd">esc</span></div><div class="cmdk-body" id="cbody"></div><div class="cmdk-ft d-only"><span><span class="kbd">↑</span><span class="kbd">↓</span>move</span><span><span class="kbd">↵</span>open</span><span><span class="kbd">esc</span>close</span></div></div>`);
  const q = $('#cq'); q.value = prefill; runSearch(prefill);
  q.oninput = () => runSearch(q.value);
  q.onkeydown = ev => {
    const rows = navRows();
    if ((ev.key === 'ArrowDown' || ev.key === 'ArrowUp') && rows.length) { ev.preventDefault(); kbIdx = (kbIdx + (ev.key === 'ArrowDown' ? 1 : -1) + rows.length) % rows.length; markKb(rows); rows[kbIdx] && rows[kbIdx].scrollIntoView({ block: 'nearest' }); }
    else if (ev.key === 'Enter') { ev.preventDefault(); rows[kbIdx] && rows[kbIdx].click(); }
    else if (ev.key === 'Escape') { ev.preventDefault(); closeCmdk(); }
  };
  $('#cmdkScrim').onclick = closeCmdk;
  setTimeout(() => q.focus(), 20);
}
function closeCmdk() { $$('.cmdk, .cmdk-scrim').forEach(x => x.remove()); }
function runSearch(q) {
  const body = $('#cbody'); if (!body) return; q = q.trim(); kbIdx = 0;
  if (!q) {
    /* the exercises of the most recent rounds (History), newest first */
    const recent = [...new Set(((PROG && PROG.history && PROG.history.rounds) || []).map(h => h.ex))].map(id => BYID[id]).filter(Boolean).slice(0, 3);
    body.innerHTML = `<div class="cmdk-hint">${['y','kj','ʉː','bil'].map(k => `<button data-try="${k}"><b>${k}</b></button>`).join('')}</div>
      ${recent.length ? `<div class="cmdk-sec eyebrow">Recent</div>${recent.map(e => row(e, `L${e.L}`)).join('')}` : ''}`;
    $$('[data-try]', body).forEach(b => b.onclick = () => { $('#cq').value = b.dataset.try; runSearch(b.dataset.try); $('#cq').focus(); });
    wireRows(); return;
  }
  const ql = q.toLowerCase(), qi = ql.replace(/:/g, 'ː');
  let sounds = FAM[ql] ? FAM[ql].slice() : [];
  const allS = new Set(IDX.flatMap(e => e.a ? [e.a, e.b] : []));
  if (allS.has(qi) && !sounds.includes(qi)) sounds.unshift(qi);
  const exS = sounds.length ? IDX.filter(e => e.a && (sounds.includes(e.a) || sounds.includes(e.b))) : [];
  const words = [], seen = new Set();
  if (ql.length >= 2) IDX.forEach(e => {
    (e.p || []).forEach(p => p.forEach(w => { if (w.toLowerCase().startsWith(ql) && !seen.has(w + e.i)) { seen.add(w + e.i); words.push({ w, e, p }); } }));
    (e.w || []).forEach(x => { const w = x[0]; if (w.toLowerCase().startsWith(ql) && !seen.has(w + e.i) && !(e.p || []).some(p => p.includes(w))) { seen.add(w + e.i); words.push({ w, e, p: null }); } });
  });
  const titles = ql.length >= 3 ? IDX.filter(e => !isSeg(e) && e.t.toLowerCase().includes(ql)) : [];
  words.sort((a, b) => (a.w.toLowerCase() === ql ? 0 : 1) - (b.w.toLowerCase() === ql ? 0 : 1) || a.w.length - b.w.length);
  const hl = w => { const i = w.toLowerCase().indexOf(ql); return i < 0 ? esc(w) : esc(w.slice(0, i)) + '<mark>' + esc(w.slice(i, i + ql.length)) + '</mark>' + esc(w.slice(i + ql.length)); };
  let h = '';
  if (sounds.length) {
    h += `<div class="cmdk-sec eyebrow">Sounds</div><div class="cmdk-snd inline">${sounds.map(s => chip(s, '', true)).join('')}</div>`;
    h += `<div class="cmdk-sec eyebrow">Contrasts · ${exS.length}</div>` + exS.slice(0, 6).map(e => row(e, `L${e.L}`)).join('');
  }
  if (titles.length) h += `<div class="cmdk-sec eyebrow">Sets</div>` + titles.slice(0, 5).map(e => row(e, `${KIND[e.k]} · L${e.L}`, hl(e.t))).join('');
  if (words.length) h += `<div class="cmdk-sec eyebrow">Words</div>` + words.slice(0, 7).map(x => row(x.e, `${exPlain(x.e)} · L${x.e.L}`, `${hl(x.w)}${x.p ? ` <span class="p">/ ${esc(x.p.find(w => w !== x.w))}</span>` : ''}`, x.w[0])).join('');
  if (!h) h = `<div class="cmdk-empty"><span class="ipa">∅</span></div>`;
  body.innerHTML = h; wireRows();
  $$('[data-snd]', body).forEach(b => b.onclick = () => { const snd = b.dataset.snd; closeCmdk(); if (S.view !== 'home') go('home'); S.sheetOpen = false; selectSound(snd); });
}
function row(e, meta, title, icon) {
  return `<button class="cmdk-row" data-ex="${e.i}"><span class="ic">${icon ? esc(icon) : isSeg(e) ? esc(e.g || e.a) : e.k === 'cl' ? 'sp' : e.k === 'wa' ? '∿' : e.k === 'st' ? 'ˈ' : '↗'}</span><span class="t">${title || exName(e)}</span><span class="m">${meta}</span>${acc(e.acc)}<span class="ret">↵</span></button>`;
}
/* Keyboard order is the visual order: the Sounds chips first, then the rows.
   A matched sound is therefore the active item, and Enter opens its drawer.
   An active chip wears its selected ring (.sel), a row its highlight (.kb). */
const navRows = () => $$('#cbody .cmdk-snd [data-snd], #cbody .cmdk-row');
function markKb(rows) { rows.forEach((x, j) => x.classList.toggle(x.classList.contains('cmdk-row') ? 'kb' : 'sel', j === kbIdx)); }
function wireRows() { $$('#cbody .cmdk-row').forEach(r => { r.onclick = () => go('detail', { ex: +r.dataset.ex }); }); const rows = navRows(); markKb(rows); rows.forEach((r, i) => { r.onmouseenter = () => { kbIdx = i; markKb(rows); }; }); }

/* =======================================================================
   HOME A — the sound map
   ======================================================================= */
const VPOS = { 'iː':[6,9], 'yː':[16.5,9], 'ɪ':[17,26], 'ʏ':[27,26], 'ʉː':[50,9], 'ʉ':[51.5,27], 'uː':[93,9], 'ʊ':[82,26],
  'eː':[20,44], 'øː':[30.5,44], 'e̞':[30,61], 'œ':[40,61], 'ə':[59,52], 'oː':[93,44], 'ɒ̝':[91,67], 'æː':[40,78], 'æ':[48,92], 'ɑː':[93,92], 'ɑ':[81,92] };
const CONS = { cols:['Labial','Dental','Retroflex','Palatal','Velar','Glottal'], rows:[
  ['Plosive', [['pʰ','b'],['t̪ʰ','d̪'],['ʈʰ','ɖ'],[],['kʰ','ɡ'],[]]],
  ['Nasal', [['m'],['n̪'],['ɳ'],[],['ŋ'],[]]],
  ['Fricative', [['f'],['s'],[],['ç','ʃ'],[],['h']]],
  ['Approx.', [['ʋ'],['l'],['ɭ'],['j'],[],[]]],
  ['Tap', [[],['ɾ'],[],[],[],[]]] ] };
function chip(s, cls = '', inline) {
  const a = soundAcc(s), a0 = soundAcc0(s), own = OWN.has(s), num = typeof a === 'number';
  const m = num && a > 0 ? Math.max(.06, a / 100) : 0, weak = a0 !== null && a0 < WEAK_T;
  const pos = !inline && VPOS[s] ? `left:${VPOS[s][0]}%;top:${VPOS[s][1]}%;` : '';
  /* "unpractised" = no answers at all (spec); 0% progress with answers keeps a ring-less filled chip */
  const unpr = S.fresh || !contrastsOf(s).some(e => e.tries);
  return `<button class="sc ${!num || a === 0 ? (unpr ? 'none' : '') : ''} ${a === 'na' ? 'na' : ''} ${weak ? 'weak' : ''} ${own ? '' : 'partner'} ${cls} ${S.sheetOpen && !S.tile && S.sel === s ? 'sel' : ''}" data-snd="${esc(s)}" style="${pos}--m:${m.toFixed(2)}" title="${esc(s)} · ${a === 'na' ? 'N/A' : num ? a + '%' : '–'}">${esc(s)}</button>`;
}
const TILES = [
  { k:'wa', name:'Word accent', sub:'Tonelag 1A – 4B', art:() => contour('L l r', 'm u u', { w:200, h:54, px:6, area:false, sw:2.5 }) + contour('Fh1 fh2 r', 'm u u', { w:200, h:54, px:6, color:'var(--weak)', area:false, sw:2.5 }) },
  { k:'st', name:'Stress', sub:'2- and 3-syllable words', art:() => contour('', 'u m u', { w:200, h:54, px:6, mode:'stress' }) },
  { k:'in', name:'Intonation', sub:'focus', art:() => `<svg viewBox="0 0 200 54"><g font-family="Gentium Book Plus, Georgia, serif" font-size="16" text-anchor="middle"><rect x="2" y="14" width="44" height="27" rx="8" fill="var(--surface-2)"/><text x="24" y="32" fill="var(--muted)">Nei,</text><rect x="52" y="14" width="56" height="27" rx="8" fill="var(--surface-2)"/><text x="80" y="32" fill="var(--muted)">jenta</text><rect x="114" y="11" width="82" height="33" rx="10" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="1.5"/><text x="155" y="33" fill="var(--accent)" font-weight="700" font-size="17">skogen</text></g></svg>` },
  { k:'cl', name:'Clusters', sub:'seil / speil · kam / kamp', art:() => `<svg viewBox="0 0 200 54"><text x="4" y="36" font-family="Gentium Book Plus, Georgia, serif" font-size="28" fill="var(--text)">s<tspan fill="var(--accent)" font-weight="700">p</tspan>eil</text><text x="92" y="34" font-family="Inter" font-size="11" fill="var(--faint)">vs</text><text x="116" y="36" font-family="Gentium Book Plus, Georgia, serif" font-size="28" fill="var(--faint)">seil</text></svg>` },
];
function homeA() {
  const tri = `<svg viewBox="0 0 560 330" preserveAspectRatio="none"><defs><linearGradient id="trapg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="var(--accent)" stop-opacity=".05"/><stop offset="1" stop-color="var(--accent)" stop-opacity="0"/></linearGradient></defs>
    <path d="M34 30 L522 30 L522 304 L224 304 Z" fill="url(#trapg)" stroke="var(--line-strong)" stroke-width="1" stroke-linejoin="round"/>
    <path d="M97 121 L522 121 M162 212 L522 212" stroke="var(--line-strong)" stroke-dasharray="1 5" stroke-linecap="round"/><path d="M278 30 L373 304" stroke="var(--line-strong)" stroke-dasharray="1 5" stroke-linecap="round"/>
    </svg><span class="axl" style="left:6%">front</span><span class="axl" style="left:50%;transform:translateX(-50%)">central</span><span class="axl" style="right:6.8%">back</span>`;
  const tiles = TILES.map(t => { const xs = IDX.filter(e => e.k === t.k);
    return `<button class="tile ${S.sheetOpen && S.tile === t.k ? 'sel' : ''}" data-tile="${t.k}" title="${t.name} · ${xs.length}"><span class="art">${t.art()}</span><span class="ft"><b>${t.name}</b>${acc(avg(xs))}</span></button>`; }).join('');
  return `<div class="wrap home">${nextUpHTML()}
    <div class="card"><div class="map-h"><h2>Vowels</h2></div>
      <div class="trap">${tri}${VOWELS.map(s => chip(s, /ː/.test(s) ? '' : 'short')).join('')}</div>
      <div class="diph inline">${DIPHS.map(s => chip(s, '', true)).join('')}</div></div>
    <div class="card"><div class="map-h"><h2>Consonants</h2></div>
      <div class="cg inline"><span></span>${CONS.cols.map(c => `<span class="ch">${c}</span>`).join('')}${CONS.rows.map(([r, cells]) => `<span class="rh">${r}</span>` + cells.map(c => `<span class="cell ${c.length ? '' : 'e'}">${c.map(s => chip(s, '', true)).join('')}</span>`).join('')).join('')}</div></div>
    <div class="tiles">${tiles}</div>
  </div>`;
}
function contrastRows(list, sel) {
  return list.map(e => {
    let name, meta;
    if (isSeg(e)) {
      const other = sel && (e.a === sel ? e.b : e.b === sel ? e.a : null);
      name = `<span class="ct">${other ? `${esc(sel)}<span class="vs">vs</span>${esc(other)}${e.pos ? `<span class="tag">${e.pos}</span>` : ''}${e.dup ? `<span class="tag">set ${e.dup}</span>` : ''}` : exName(e)}</span>`;
      meta = `L${e.L} · <span class="w">${esc(e.p.slice(0, 2).map(p => p.join(' / ')).join(' · '))}</span>`;
    } else { name = `<span class="ct ${e.k === 'cl' ? '' : 'ui'}">${exName(e)}</span>`; meta = `L${e.L} · ${e.n}`; }
    return `<button class="crow ${e.acc === 'na' ? 'na' : ''}" data-ex="${e.i}">${name}<span class="cm">${meta}${S.mixed ? dstrip(DIAL.map(d => exPctD(e, d)), 'sm') : ''}</span>${acc(e.acc)}</button>`;
  }).join('');
}
function pairDrawerHTML() {
  const e = IDX[S.ex], pi = S.pair, it = itemsOf(e)[pi], av = availD(e, pi), ms = PM(e), cur = DIAL.indexOf(S.dialect);
  const close = `<button class="dclose" data-close title="esc">${I.x}</button>`;
  const words = e.k === 'in' ? `<span class="w" style="font-size:20px">${esc(itemLabel(e, pi))}</span>` : it.map(w => `<button class="cbtn" data-play="${esc(w)}"><span class="pb">${I.play}</span>${esc(w)}</button>`).join('');
  let body;
  if (S.mixed) body = `<div class="pd-sec">${dialMatrix(e, pi)}</div>`;
  else if (!av[cur]) body = `<div class="empty-state"><span class="tag">N/A</span><span class="faint">${S.dialect}</span></div>`;
  else body = ms.map(m => { const c = cell(e, pi, m, S.dialect), h = c.h.slice(-8);
    return `<div class="pd-row"><span class="mi3" title="${MODES[m].name}">${I[MODES[m].icon]}</span><b>${MODES[m].name}</b><span class="hist">${h.map(x => `<i class="${x ? 'y' : 'n'}">${x ? '✓' : '✕'}</i>`).join('') || '<span class="faint">—</span>'}</span><span class="pd-s ${c.s >= 3 ? 'done' : ''}">${c.s >= 3 ? '✓' : `${c.s}/3`}</span></div>`; }).join('');
  return `<span class="sheet-grip" data-close></span><div class="panel-top">${close}<div class="row" style="flex-wrap:wrap;gap:8px">${words}<span style="flex:1"></span>${ring(pairPctCur(e, pi), 56, 5)}</div>
    <div class="pd-meta">${S.mixed ? dstrip(DIAL.map(d => pairPct(e, pi, d)), 'lg') : `<span class="chip">${S.dialect} ${VOICE[S.dialect] === 'male' ? '♂' : '♀'}</span>`}<span style="flex:1"></span><button class="iconbtn more" data-more="${pi}" title="More">⋯</button></div></div>
    <div class="panel-list">${body}</div>`;
}
function drawerHTML() {
  if (S.view === 'detail' && S.pair !== undefined && S.pair !== null) return pairDrawerHTML();
  const close = `<button class="dclose" data-close title="esc">${I.x}</button>`;
  if (S.tile) {
    const t = TILES.find(x => x.k === S.tile), list = IDX.filter(e => e.k === S.tile);
    return `<span class="sheet-grip" data-close></span><div class="panel-top">${close}<div class="tart">${t.art()}</div><div class="dname">${t.name}</div></div><div class="panel-list">${contrastRows(list)}</div>`;
  }
  const num = v => typeof v === 'number' ? v : 101;
  const s = S.sel, a = soundAcc(s), list = contrastsOf(s).sort((x, y) => (y.g === s) - (x.g === s) || num(x.acc) - num(y.acc));
  return `<span class="sheet-grip" data-close></span><div class="panel-top">${close}<div class="row"><span class="big">${esc(s)}</span><span style="flex:1"></span>${ring(a, 56, 5)}</div>${S.mixed ? `<div style="margin-top:12px">${dstrip(DIAL.map(d => soundPctD(s, d)), 'lg')}</div>` : ''}</div>
    <div class="panel-list">${list.length ? contrastRows(list, s) : `<div class="empty-state"><span class="ipa" style="font-size:40px;color:var(--faint)">∅</span></div>`}</div>`;
}
function markSel() {
  $$('#main [data-snd]').forEach(b => b.classList.toggle('sel', S.sheetOpen && !S.tile && b.dataset.snd === S.sel));
  $$('#main [data-tile]').forEach(b => b.classList.toggle('sel', S.sheetOpen && S.tile === b.dataset.tile));
}
function setDrawer(open) {
  S.sheetOpen = !!open;
  const d = $('#drawer'), sc = $('#scrim');
  if (d) { d.classList.toggle('open', S.sheetOpen); d.setAttribute('aria-hidden', String(!S.sheetOpen)); }
  if (sc) sc.classList.toggle('open', S.sheetOpen);
  $('#device').classList.toggle('dopen', S.sheetOpen && S.view === 'home');
  if (!S.sheetOpen) $$('.prow.sel').forEach(r => r.classList.remove('sel'));
  markSel();
}
function fillDrawer() {
  const d = $('#drawer'); d.innerHTML = drawerHTML();
  const l = $('.panel-list', d); if (l) l.scrollTop = 0;
  $$('[data-ex]', d).forEach(b => b.onclick = () => go('detail', { ex: +b.dataset.ex }));
  $$('[data-close]', d).forEach(b => b.onclick = () => setDrawer(false));
  $$('[data-play]', d).forEach(b => b.onclick = ev => { ev.stopPropagation(); playWord(b.dataset.play, b.querySelector('.pb')); });
  $$('[data-more]', d).forEach(b => b.onclick = ev => { ev.stopPropagation(); openPairMenu(b, +b.dataset.more); });
}
function selectPair(pi) { if (S.sheetOpen && S.pair === pi) return setDrawer(false); S.pair = pi; fillDrawer(); setDrawer(true); $$('.prow').forEach(r => r.classList.toggle('sel', +r.dataset.pi === pi)); }
/* same symbol toggles, another symbol switches; always synchronous, no hover state */
function selectSound(s) { if (S.sheetOpen && !S.tile && S.sel === s) return setDrawer(false); S.sel = s; S.tile = null; fillDrawer(); setDrawer(true); }
function selectTile(k) { if (S.sheetOpen && S.tile === k) return setDrawer(false); S.tile = k; fillDrawer(); setDrawer(true); }
document.addEventListener('click', e => {
  if (!(S.view === 'home' || S.view === 'detail') || !S.sheetOpen) return;
  if (!document.contains(e.target) || e.target.closest('#drawer, [data-snd], [data-tile], [data-pi], .cmdk, .mk, .pmenu, .toast')) return;
  setDrawer(false); $$('.prow.sel').forEach(r => r.classList.remove('sel'));
});

/* =======================================================================
   LOADING (skeleton)
   ======================================================================= */
function loadingHTML() {
  return `<div class="wrap home"><div class="card"><div class="sk" style="height:16px;width:90px;margin-bottom:30px"></div><div style="position:relative;aspect-ratio:560/330">${VOWELS.map(s => `<span class="sk" style="position:absolute;left:${VPOS[s][0]}%;top:${VPOS[s][1]}%;width:42px;height:42px;border-radius:99px;transform:translate(-50%,-50%)"></span>`).join('')}</div></div>
    <div class="card"><div class="sk" style="height:16px;width:120px;margin-bottom:16px"></div><div class="sk" style="height:220px"></div></div>
    <div class="tiles">${[1, 2, 3, 4].map(() => '<div class="sk" style="height:110px;border-radius:18px"></div>').join('')}</div></div>`;
}

/* =======================================================================
   DETAIL
   ======================================================================= */
const MODES = {
  identify: { name:'Identify', icon:'identify', desc:'Hear one word. Pick it from its pair, or from the whole set.' },
  axb: { name:'Match', icon:'axb', desc:'AXB · hear word, mystery, word — which word was the mystery?' },
  focusq: { name:'Which question?', icon:'focusq', desc:'Hear one stressed answer; pick the question it answers.' },
  focus: { name:'Focus', icon:'focus', desc:'Hear the question; pick the answer take whose focus fits it.' },
  write: { name:'Write it', icon:'write', desc:'Hear it, type it. A letter diff shows what you missed.' },
  tone: { name:'Tone sketch', icon:'tone', desc:'Hear a word, pick the pitch contour you heard.' },
  record: { name:'Record & compare', icon:'record', desc:'Say it, hear yours against the reference, grade the match.' },
};
const modesFor = e => e.k === 'wa' || e.k === 'st' ? ['tone','axb','identify','write','record'] : e.k === 'in' ? ['focus', 'focusq'] : ['axb','identify','write','record'];
const bestFor = (e, m) => e.best && e.best[m] !== undefined ? e.best[m] : null;
/* a pair's miss rate on this exercise, from the answers table (0 = none/unknown) */
const pairMiss = (e, p) => { const m = PROG && PROG.pairmiss && PROG.pairmiss[e.id]; return (m && m[[p[0], p[1]].sort((x, y) => x.toLowerCase() < y.toLowerCase() ? -1 : 1).join('|')]) || 0; };
/* the small contour beside a word-accent / stress word in the pair list (spec: "each word playable, with its contour sketch") */
const miniContour = w => { const [tp, sp] = TP[w] || ['', '']; if (!tp && !sp) return ''; const st = !tp; return `<span class="mcs" title="${st ? stressLabel(sp) : toneLabel(tp)}">${contour(st ? '' : tp, sp, { w:60, h:26, px:4, area:false, sw:2.4, mode: st ? 'stress' : null, color: st || isT1(tp) ? 'var(--accent)' : 'var(--weak)' })}</span>`; };
function lacGrids() {
  const grid = (g, gi) => {
    const au = true;   /* the mockup embedded audio for the first group only; every group has its takes here */
    const head = g.a.map(a => `<button class="lac-h" ${au ? `data-play="${esc(aKey(a))}"` : 'disabled'} title="${esc(a.t)}">${au ? `<span class="pb">${I.play}</span>` : ''}<span class="w">${emphA(a)}</span></button>`).join('');
    const rows = g.q.map(q => `<button class="lac-q" ${au ? `data-play="${esc(q.t)}"` : 'disabled'}>${au ? `<span class="pb">${I.play}</span>` : ''}<span class="w">${emphQ(q.t, g)}</span></button>`
      + g.a.map((a, k) => `<button class="lac-c ${q.c === k ? 'ok' : ''}" ${au ? `data-pq="${esc(q.t)}" data-pa="${esc(aKey(a))}"` : 'disabled'}>${q.c === k ? '✓' : ''}</button>`).join('')).join('');
    return `<details class="lac" ${gi === 0 ? 'open' : ''}><summary><span class="w">${esc(g.a[0].t)}</span>${g.a.some(a => a.t !== g.a[0].t) ? `<span class="w faint"> · ${esc(g.a.slice(1).map(a => a.t).filter(t => t !== g.a[0].t).filter((t, i, xs) => xs.indexOf(t) === i).join(' · '))}</span>` : ''}<span class="sub">${g.q.length}×${g.a.length}</span>${au ? '<span class="chip" style="height:20px">♪</span>' : ''}</summary><div class="lac-grid"><span></span>${head}${rows}</div></details>`;
  };
  return `<div class="card"><div class="card-h"><h2>Trials</h2><span class="sub">${LAC.reduce((n, g) => n + g.q.length, 0)}</span></div>${LAC.map(grid).join('')}</div>`;
}
function prow(e, pi) {
  const it = itemsOf(e)[pi], ms = PM(e), av = availD(e, pi), cur = DIAL.indexOf(S.dialect), na = !S.mixed && !av[cur];
  const pros = e.k === 'wa' || e.k === 'st';
  const words = e.k === 'in' ? `<span class="w pl1">${esc(itemLabel(e, pi))}</span>` : it.map((w, k) => `<button class="word ${k ? 'r' : ''}" data-play="${esc(w)}"><span class="pb ${hasAudio(w) ? '' : 'dim'}">${I.play}</span><span class="t">${esc(w)}</span>${pros ? miniContour(w) : ''}</button>`).join('<span class="x">vs</span>');
  const cells = ms.map(m => {
    if (S.mixed) { const ds = DIAL.filter((d, k) => av[k]), done = ds.filter(d => cell(e, pi, m, d).s >= 3).length;
      return `<span class="mc mix ${ds.length && done === ds.length ? 'done' : ''}" title="${MODES[m].name} · ${done}/${ds.length}"><span class="mf"><i style="height:${ds.length ? done / ds.length * 100 : 0}%"></i></span></span>`; }
    const c = cell(e, pi, m, S.dialect);
    return `<span class="mc ${c.s >= 3 ? 'done' : ''}" title="${MODES[m].name} · ${Math.min(3, c.s)}/3">${c.s >= 3 ? '✓' : `<span class="d3">${[0, 1, 2].map(i => `<i class="${i < c.s ? 'on' : ''}"></i>`).join('')}</span>`}</span>`;
  }).join('');
  const pct = pairPctCur(e, pi);
  return `<div class="prow ${na ? 'na' : ''} ${S.sheetOpen && S.pair === pi ? 'sel' : ''}" data-pi="${pi}" role="button" tabindex="0"><div class="pw2">${words}</div>
    ${S.mixed ? dstrip(DIAL.map(d => pairPct(e, pi, d)), 'sm') : '<span class="dsx"></span>'}<div class="cells">${na ? `<span class="tag" title="no recordings in ${S.dialect}">N/A</span>` : cells}</div><span class="pp">${pct === 'na' ? '' : pct + '%'}</span><button class="iconbtn more" data-more="${pi}" title="More">⋯</button></div>`;
}
function openPairMenu(btn, pi) {
  const e = IDX[S.ex], label = itemLabel(e, pi), nd = availD(e, pi).filter(Boolean).length;
  const m = openMenu(btn, `<button class="pm-row danger" data-clear1>${I.replay}<span class="pm-l">Clear progress</span></button>`);
  $('[data-clear1]', m).onclick = () => {
    m.innerHTML = `<div class="pm-conf"><b>Clear <span class="w">${esc(label)}</span>?</b><span class="faint">${nd} ${nd === 1 ? 'dialect' : 'dialects'} · ${PM(e).length} modes</span><div class="pm-btns"><button class="btn" data-cancel>${I.x}</button><button class="btn dangerb" data-clear2>Clear</button></div></div>`;
    $('[data-cancel]', m).onclick = closeMenu;
    $('[data-clear2]', m).onclick = () => { closeMenu(); clearPair(e, pi); };
  };
  return m;
}
/* Clear = a server-side reset (answers are kept); Undo undoes that reset */
async function clearPair(e, pi) {
  const key = e.ik[pi], body = JSON.stringify({ ex: e.id, key });
  const post = url => fetch(url, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body });
  let r; try { r = await post('api/v1/pairs/reset'); } catch (err) { r = null; }
  if (!r || !r.ok) { if (!r || await isDbDown(r)) setDbDown(true); toast(`<span class="w">${esc(itemLabel(e, pi))}</span> · not cleared`); return; }
  const rid = (await r.json().catch(() => ({}))).id;
  const snap = (CELLS[e.id] || {})[key];
  if (CELLS[e.id]) delete CELLS[e.id][key];
  bump(); refreshDetail();
  toastUndo(`<span class="w">${esc(itemLabel(e, pi))}</span> · cleared`, async () => {
    /* undo THIS reset only; the server refuses (409) if a later Clear came after it */
    let u; try { u = await fetch('api/v1/pairs/undo', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ex: e.id, key, id: rid }) }); } catch (err) { u = null; }
    if (!u || !u.ok) { toast(`<span class="w">${esc(itemLabel(e, pi))}</span> · undo failed`); return; }
    if (snap) (CELLS[e.id] = CELLS[e.id] || {})[key] = snap;
    bump(); refreshDetail();
  });
}
function refreshDetail() { if (S.view !== 'detail') return; const sc = $('#scroller').scrollTop, wy = window.scrollY, open = S.sheetOpen, pi = S.pair; go('detail', { keepScroll: true }); $('#main .screen').style.animation = 'none'; $('#scroller').scrollTop = sc; if (S.dev === 'desk') window.scrollTo(0, wy); if (open && pi !== null && pi !== undefined) { S.pair = pi; fillDrawer(); setDrawer(true); } }
function toastUndo(msg, undo) {
  $$('.toast').forEach(t => t.remove()); const t = document.createElement('div'); t.className = 'toast'; t.innerHTML = `${msg}<button class="tbtn">Undo</button>`; $('#device').appendChild(t);
  $('.tbtn', t).onclick = () => { t.remove(); undo(); }; clearTimeout(toastT); toastT = setTimeout(() => t.remove(), 7000);
}
function detail(e) {
  const pros = e.k === 'wa' || e.k === 'st';
  const title = isSeg(e) ? `<div class="det-title">${esc(e.a)}<span class="vs">vs</span>${esc(e.b)}</div>` : `<div class="det-title ${e.k === 'cl' ? '' : 'ui'}">${exName(e)}</div>`;
  const ms = modesFor(e);
  const modes = ms.map((m, k) => { const b = bestFor(e, m);
    return `<button class="mode ${k === 0 ? 'first' : ''}" data-start="${e.i}" data-mode="${m}" title="${MODES[m].desc}"><span class="kbd">${k + 1}</span><span class="mi">${I[MODES[m].icon]}</span><b>${MODES[m].name}</b>
      ${m === 'identify' ? `<span class="idvar" data-idvar><span class="${S.idvar === 'pair' ? 'on' : ''}" data-v="pair" title="pair">2</span><span class="${S.idvar === 'set' ? 'on' : ''}" data-v="set" title="whole set">${e.p && e.p.length ? e.p.length * 2 : e.n}</span></span>` : ''}
      <span class="ft">${m === 'record' || b === null ? '' : `<span title="best round">${b}/10</span>`}</span></button>`; }).join('');
  let words = '';
  if (isSeg(e) || e.k === 'cl' || (pros && e.p.length)) {
    const ps = itemsOf(e).slice(0, isSeg(e) ? 99 : 18);
    words = `<div class="card"><div class="card-h"><h2>Pairs</h2><span class="sub">${e.p.length}</span><span class="sp"></span><span class="mhead">${PM(e).map(m => `<span title="${MODES[m].name}">${I[MODES[m].icon]}</span>`).join('')}</span></div>
      <div class="plist">${ps.map((p, pi) => prow(e, pi)).join('')}</div>
      ${e.p.length > ps.length ? `<p class="faint" style="font-size:12.5px;margin:12px 0 0">+${e.p.length - ps.length}</p>` : ''}
      ${e.x && e.x.length ? `<div class="unp" title="no partner found"><span class="ipa faint">∅</span>${e.x.slice(0, 16).map(w => `<span class="chip w">${esc(w)}</span>`).join('')}</div>` : ''}</div>`;
  }
  if (pros) {
    const groups = {}; e.w.forEach(w => { const key = e.k === 'st' ? w[2] : w[1]; if (key) (groups[key] = groups[key] || []).push(w); });
    words += `<div class="card"><div class="card-h"><h2>${e.k === 'st' ? 'Stress' : 'Tone'}</h2><span class="sub">${e.n}</span></div>
      ${Object.entries(groups).sort((a, b) => b[1].length - a[1].length).map(([k, ws]) => `<div class="pat">${contour(e.k === 'st' ? '' : k, ws[0][2], { w:140, h:48, px:8, mode: e.k === 'st' ? 'stress' : null, color: e.k === 'st' || isT1(k) ? 'var(--accent)' : 'var(--weak)' })}<div style="min-width:0"><b style="font-weight:600;font-size:14px">${e.k === 'st' ? stressLabel(k) : toneLabel(k)}</b><div class="ws">${ws.slice(0, 10).map(w => esc(w[0])).join(' · ')}</div></div><span class="num muted" style="font-size:13px">${ws.length}</span></div>`).join('')}</div>`;
  }
  if (e.k === 'in') words = `<div class="card"><div class="card-h"><h2>Groups</h2><span class="sub">${LAC.length}</span><span class="sp"></span><span class="mhead">${PM(e).map(m => `<span title="${MODES[m].name}">${I[MODES[m].icon]}</span>`).join('')}</span></div><div class="plist">${LAC.map((g, pi) => prow(e, pi)).join('')}</div></div>` + lacGrids(); else if (false) words = `<div class="card"><div class="card-h"><h2>Sentences</h2><span class="sub">${e.n}</span></div><div style="display:grid;gap:8px">${e.w.slice(0, 12).map(w => `<div style="display:flex;gap:10px;align-items:center"><span class="tag">${w[1] === 'Questions' ? '?' : '.'}</span><span class="w" style="font-size:16px">${esc(w[0])}</span></div>`).join('')}</div></div>`;
  const mx = Math.max(...e.ds, 1);
  const dials = DIAL.map((d, k) => `<div class="dial ${(!S.mixed && d === S.dialect) ? 'cur' : ''}"><span>${d}</span><span class="sx" title="${VOICE[d]}">${VOICE[d] === 'male' ? '♂' : '♀'}</span><span class="bar"><i style="width:${e.ds[k] / mx * 100}%"></i></span><span class="n">${e.ds[k] || '—'}</span></div>`).join('');
  return `<div class="wrap">
    <button class="back" data-back title="Back">${I.back}</button>
    <div class="det-hero"><div><div class="eyebrow">L${e.L} · ${e.g ? `<span class="ipa" style="text-transform:none;letter-spacing:0;font-size:14px">${esc(e.g)}</span>` : KIND[e.k]}</div>${title}
      <div class="det-meta">${e.p && e.p.length ? `<span class="chip">${e.p.length} pairs</span>` : `<span class="chip">${e.n}</span>`}${e.pos ? `<span class="chip">${e.pos}</span>` : ''}</div></div>
      <div class="det-stats">${ring(e.acc, 62, 5)}<div class="stat" title="answers"><b>${e.tries}</b><span>${I.identify.replace('<svg', '<svg width="13" height="13"')}</span></div>${typeof e.acc !== 'number' || !e.acc ? '' : `<div class="spk" title="last 12 rounds">${spark(e.trend)}</div>`}</div></div>
    <div class="det-grid"><div><div class="modes">${modes}</div>${words}</div>
      <div><div class="card"><div class="card-h"><h2>Voices</h2></div><div class="dials">${dials}</div></div></div></div>
    <div class="sticky-start p-only"><button class="btn primary lg" data-start="${e.i}" data-mode="${ms[0]}">${I[MODES[ms[0]].icon]} ${MODES[ms[0]].name}</button></div></div>`;
}

/* =======================================================================
   DRILL ENGINE
   ======================================================================= */
let D = null;
/* Intonation · Focus — every LAC trial (calst_intonation.json, grouped by
   ore-backend). An item is one trial: its question, and the three takes of
   the answer, exactly one of them CALST's CAnswer. Options are take indices. */
const aKey = a => a.t + '|' + a.w;
const emphA = a => { const t = esc(a.t), i = a.w ? t.indexOf(a.w) : -1; return i < 0 ? t : t.slice(0, i) + `<b>${a.w}</b>` + t.slice(i + a.w.length); };
const strip = w => w.toLowerCase().replace(/[.,?!]/g, '');
const groupSentence = g => g.a.map(a => a.t).filter((t, i, xs) => xs.indexOf(t) === i).join(' · ');
function emphQ(qt, g) {
  const ws = qt.split(' '), ans = new Set(g.a.flatMap(a => a.t.split(' ').map(strip)));
  let hit;
  if (/^hv/i.test(ws[0])) hit = new Set([0].concat(/^(gjør|skjer)$/.test(strip(ws[1] || '')) ? [1] : []));
  else { const idx = ws.map((w, k) => ans.has(strip(w)) ? -1 : k).filter(k => k >= 0); hit = new Set(idx.length && idx.length <= 3 ? idx : []); }
  return ws.map((w, k) => { if (!hit.has(k)) return esc(w); const m = w.match(/^(.*?)([.,?!]*)$/); return `<i class="trg">${esc(m[1])}</i>${esc(m[2])}`; }).join(' ');
}
function newRound(base) { base.prevPron = PROG && PROG.bytype && PROG.bytype.pron ? PROG.bytype.pron.acc : null; return Object.assign({ round: (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random().toString(16).slice(2)), k: 0, res: [], answered: false, idvar: 'pair' }, base); }
async function startFocus(e, opts) {
  const mixed = await mixedCells(e, 'focus', opts);
  if (mixed && mixed.empty) return;
  const pool = opts.items ? null : LAC.flatMap(g => g.q.map(q => ({ g, q })));
  const n = opts.n || S.len, order = [];
  if (pool && !mixed) while (order.length < n) order.push(...shuffle(pool));
  const focusItem = ({ g, q }) => ({ g, pi: LAC.indexOf(g), q: q.t, a: groupSentence(g), target: String(q.c), options: g.a.map((a, k) => String(k)), pair: [q.t], tq: q.take, take: q.take, takes: g.a.map(a => a.take), ex: e });
  const items = opts.items || (mixed ? mixed.items.map(c => { const g = LAC[c.i]; return Object.assign(focusItem({ g, q: pick(g.q) }), { d: c.d }); }) : order.slice(0, n).map(focusItem));
  D = newRound({ mixed: mixed && S.mixed ? { size: mixed.size, left: mixed.left } : null, ex: e, poolEx: e, mode: 'focus', items, label: opts.label, prevAcc: e.acc0, restart: () => startFocus(e, opts) });
  go('drill');
}
async function startFocusQ(e, opts) {
  const mixed = await mixedCells(e, 'focusq', opts);
  if (mixed && mixed.empty) return;
  const cands = g => g.a.map((a, t) => ({ g, a, t })).filter(x => g.q.some(q => q.c === x.t));
  const pool = opts.items ? null : LAC.flatMap(cands);
  const n = opts.n || S.len, order = [];
  if (pool && !mixed) while (order.length < n) order.push(...shuffle(pool));
  const qItem = ({ g, a, t }) => { const q = g.q.find(q => q.c === t);
    return { g, pi: LAC.indexOf(g), a, target: q.t, options: g.q.map(q => q.t), pair: [aKey(a)], take: a.take, ex: e }; };
  const items = opts.items || (mixed ? mixed.items.map(c => Object.assign(qItem(pick(cands(LAC[c.i]))), { d: c.d })) : order.slice(0, n).map(qItem));
  D = newRound({ mixed: mixed && S.mixed ? { size: mixed.size, left: mixed.left } : null, ex: e, poolEx: e, mode: 'focusq', items, label: opts.label, prevAcc: e.acc0, restart: () => startFocusQ(e, opts) });
  go('drill');
}
/* The pairs a drill draws from. Contrast, cluster and minimal-pair prosody
   sets use their reconstructed pairs; a word-accent or stress CLASSIFICATION
   set (no pairs) pairs each word with a word of another pattern, so every
   mode still has two things to tell apart. Only words with a take count. */
function drillPairs(e) {
  const ok = p => hasAudio(p[0]) && hasAudio(p[1]);
  if (e.p && e.p.filter(ok).length) return e.p.filter(ok);
  if (!(e.k === 'wa' || e.k === 'st')) return (e.p || []).filter(ok);
  const cls = w => e.k === 'wa' ? (w[1] ? (isT1(w[1]) ? 1 : 2) : 0) : w[2];
  const ws = (e.w || []).filter(w => (e.k === 'wa' ? w[1] : w[2]) && hasAudio(w[0]));
  return shuffle(ws).slice(0, 40).map(w => { const other = ws.filter(x => cls(x) !== cls(w)); return other.length ? [w[0], pick(other)[0]] : null; }).filter(Boolean);
}
/* Mixed rounds (All dialects): the unfinished (item × dialect) cells of
   this exercise and mode, up to 3 × the round length, dialects spread —
   chosen by ore-backend (api/v1/mixed-round). null = an ordinary round. */
async function mixedCells(e, mode, opts) {
  const les = opts.lesson;   /* a Path step: restricted to the cells below `level` (ore-learning-path) */
  if ((!S.mixed && !les) || opts.pairs || opts.items || opts.label || !PM(e).includes(mode)) return null;
  try {
    const r = await fetch(`api/v1/mixed-round?ex=${encodeURIComponent(e.id)}&mode=${mode}&len=${S.len}` + (les ? `&level=${les.level}` : '') + (les && !S.mixed ? `&dialect=${encodeURIComponent(S.dialect)}` : ''), { credentials: 'same-origin' });
    if (!r.ok) return null;
    const m = await r.json();
    if (!m.items.length) { toast('✓ all dialects done'); return { size: 0, left: 0, items: [], empty: true }; }
    return m;
  } catch (err) { return null; }
}
/* a take of `w` in dialect `d` (the cell's dialect); the cell exists only where both words have one */
function takeD(w, d, avoid) {
  const all = (AUDIO[w] || []).filter(t => t.d === d && (!avoid || t.u !== avoid.u));
  const c = all.length ? all : (AUDIO[w] || []).filter(t => t.d === d);
  return c.length ? Object.assign({}, pick(c), { fb: false }) : takeFor(w, avoid);
}
const piOf = (e, p, target) => { const ik = e.ik || [], k = ik.indexOf([...p].sort((x, y) => x.toLowerCase() < y.toLowerCase() ? -1 : x.toLowerCase() > y.toLowerCase() ? 1 : 0).join('|')); return k >= 0 ? k : ik.indexOf(target); };
/* the dialect an item's answer counts for: the take actually played */
const playedD = it => { const t = D && D.mode === 'axb' ? it.X : D && D.mode === 'focus' ? it.tq : it.take; return t ? t.d : null; };
async function startDrill(exI, mode, opts = {}) {
  const e = IDX[exI];
  if (mode === 'focus') return startFocus(e, opts);
  if (mode === 'focusq') return startFocusQ(e, opts);
  await ensureTakes(opts.exIds || [e.id]);
  const mixed = await mixedCells(e, mode, opts);
  if (mixed && mixed.empty) return;
  if (mixed) {
    const ws = e.w || [], cls = w => e.k === 'wa' ? (w[1] ? (isT1(w[1]) ? 1 : 2) : 0) : w[2];
    const items = mixed.items.map(c => {
      let p = itemsOf(e)[c.i].slice();
      if (p.length === 1) {   /* a classification-set word: pair it with a word of another pattern recorded in that dialect */
        const me = ws.find(w => w[0] === p[0]) || [p[0], '', ''];
        const other = ws.filter(w => w[0] !== p[0] && cls(w) !== cls(me) && (AUDIO[w[0]] || []).some(t => t.d === c.d));
        if (!other.length) return null;   /* no partner recorded in that dialect: skip, never a same-word pair */
        p = [p[0], pick(other)[0]];
      }
      const target = p.length === 2 && itemsOf(e)[c.i].length === 1 ? p[0] : pick(p);
      const it = { pair: p, target, ex: e, pi: c.i, d: c.d, take: takeD(target, c.d), options: p };
      if (mode === 'axb') {
        const [A, B] = p;
        /* ~1/3 of the trials are cross-dialect: X in the cell's dialect, A and B in another dialect
           where both words are recorded. A random sample — never the dialect × dialect product. */
        const refs = S.mixed && Math.random() < 1 / 3 ? DIAL.filter(r => r !== c.d && [A, B].every(w => (AUDIO[w] || []).some(t => t.d === r))) : [];
        const rd = refs.length ? pick(refs) : c.d;
        if (rd !== c.d) it.refD = rd;
        it.A = takeD(A, rd); it.B = takeD(B, rd);
        it.X = takeD(target, c.d, rd === c.d ? (target === A ? it.A : it.B) : undefined);
        it.ansAB = target === A ? 'A' : 'B';
      }
      return it;
    }).filter(Boolean);
    if (!items.length) { toast('✓ all dialects done'); return; }
    D = newRound({ ex: e, poolEx: e, mode, items, idvar: 'pair', prevAcc: e.acc0, mixed: S.mixed ? { size: mixed.size, left: mixed.left } : null, restart: () => startDrill(exI, mode, opts) });
    go('drill'); return;
  }
  const pairs = opts.pairs || drillPairs(e), n = opts.n || S.len, idvar = opts.idvar || S.idvar;
  if (!pairs.length) { toast(`<span class="w">${esc(exPlain(e))}</span> · no takes`); return; }
  const order = []; while (order.length < n) order.push(...shuffle(pairs.map((p, k) => k)));
  const flat = [...new Set(pairs.flat())];
  const items = opts.items ? opts.items.map(it => Object.assign({}, it)) : [];
  if (!opts.items) for (let k = 0; k < n; k++) {
    const p = pairs[order[k]].slice(), target = pick(p);
    const it = { pair: p, target, ex: opts.exFor ? opts.exFor(p) : e };
    /* whole set: the item's pair plus the rest of the set, at most 12 words */
    it.options = mode === 'identify' && idvar === 'set' && !opts.pairs ? shuffle([...new Set([...p, ...shuffle(flat.filter(w => !p.includes(w))).slice(0, 10)])]) : p;
    items.push(it);
  }
  items.forEach(it => {
    it.pi = piOf(it.ex || e, it.pair, it.target);
    it.take = takeFor(it.target);
    if (mode === 'axb') { const [A, B] = it.pair; it.A = takeFor(A); it.B = takeFor(B); it.X = takeFor(it.target, it.target === A ? it.A : it.B); it.ansAB = it.target === A ? 'A' : 'B'; }
  });
  D = newRound({ ex: e, poolEx: e, mode, items, label: opts.label, idvar, prevAcc: e.acc0, restart: () => startDrill(exI, mode, opts) });
  go('drill');
}
const drillTitle = () => D.label || exPlain(D.poolEx);
function pipsHTML() { return D.items.map((it, k) => { const r = D.res[k]; return `<i class="${r ? (D.mode === 'record' ? ['bad','mid','ok'][r.grade] : r.ok ? 'ok' : 'bad') : k === D.k ? 'cur' : ''}"></i>`; }).join(''); }
function renderItem() {
  const it = D.items[D.k], m = D.mode, root = $('#drill');
  D.answered = !!D.res[D.k];
  if (m === 'record' && D.recorded !== D.k) D.userTake = null;
  const sub = MODES[m].name + (m === 'identify' && D.idvar === 'set' && !D.label ? ' · set' : '') + ' · ' + (D.mixed ? it.d : S.mixed ? 'mixed' : S.dialect);
  const listen = () => `<div class="listen"><button class="bigplay" id="bp" title="space">${I.big}</button><canvas class="viz" id="viz"></canvas></div><div class="aerr" id="aerr"></div>`;
  let stage = '', dock = '';
  if (m === 'identify') {
    const n = it.options.length;
    stage = listen();
    dock = `<div class="opts">${it.options.map((w, k) => `<button class="opt ${n > 2 ? 'small' : ''}" data-ans="${esc(w)}"><span class="kbd">${k + 1}</span>${esc(w)}</button>`).join('')}</div>`;
  } else if (m === 'axb') {
    stage = `<div class="axb" title="AXB">${['A','B','X'].map(L => L === 'X'
        ? `<button class="axt x" data-axt="X" title="space"><span class="L">${I.speaker}</span><span class="w" data-w="X">?</span><span class="s" data-s="X"></span></button>`
        : `<button class="axt" data-axt="${L}"><span class="pb">${I.play}</span><span class="L w">${esc(it.pair[L === 'A' ? 0 : 1])}</span><span class="s" data-s="${L}"></span></button>`).join('')}</div><canvas class="viz" id="viz"></canvas><div class="aerr" id="aerr"></div>`;
    dock = `<div class="opts">${it.pair.map((w, k) => `<button class="opt" data-ans="${k ? 'B' : 'A'}"><span class="kbd">${k + 1}</span>${esc(w)}</button>`).join('')}</div>`;
  } else if (m === 'write') {
    stage = listen();
    dock = `<form class="typed" id="wform" autocomplete="off" style="margin:0 auto"><input id="win" spellcheck="false" autocapitalize="off" placeholder="…" enterkeyhint="done"><span class="kbd">↵</span></form><div class="letters">${['æ','ø','å','é','ô'].map(l => `<button data-letter="${l}">${l}</button>`).join('')}</div>`;
  } else if (m === 'tone') {
    const st = D.poolEx.k === 'st';
    stage = listen();
    /* Word accent: tone 1 on the left in the accent colour, tone 2 on the right
       in orange — by the word's TONE, never by the pair's order (the mockup's
       bindene / bindende screen; the same colours as every sketch in the app). */
    const tc = w => isT1((TP[w] || [''])[0]) ? 1 : 2;
    const opts = st ? it.pair : [...it.pair].sort((a, b) => tc(a) - tc(b));
    dock = `<div class="opts">${opts.map((w, k) => { const [tp, sp] = TP[w] || ['', '']; return `<button class="opt tone" data-ans="${esc(w)}" title="${st ? stressLabel(sp) : toneLabel(tp)}"><span class="kbd">${k + 1}</span>${contour(st ? '' : tp, sp, { w:240, h:104, mode: st ? 'stress' : null, color: (st ? k : tc(w) === 2) ? 'var(--weak)' : 'var(--accent)', labels: true, word: D.answered ? w : '' })}<span class="lab">${st ? stressLabel(sp).replace('Stress on ', 'ˈ ').replace(' syllable', '') : isT1(tp) ? 'Tone 1' : 'Tone 2'}</span></button>`; }).join('')}</div>`;
  } else if (m === 'focusq') {
    stage = `<div class="listen"><button class="bigplay" id="bp" title="space">${I.big}</button><canvas class="viz" id="viz"></canvas></div>
      <div class="asent w">${D.answered ? emphA(it.a) : esc(it.a.t)}</div><div class="aerr" id="aerr"></div>`;
    dock = `<div class="qcards">${it.options.map((q, k) => `<div class="opt qcard" data-ans="${esc(q)}" role="button" tabindex="0"><span class="kbd">${k + 1}</span><button class="pb tplay" data-qp="${esc(q)}" title="play">${I.play}</button><span class="qt w">${D.answered ? emphQ(q, it.g) : esc(q)}</span></div>`).join('')}</div>`;
  } else if (m === 'focus') {
    stage = `<div class="listen"><button class="bigplay" id="bp" title="space">${I.big}</button><canvas class="viz" id="viz"></canvas></div>
      <div class="fq ${D.answered ? 'shown' : ''}">${D.answered ? esc(it.q) : '?'}</div><div class="asent w">${esc(it.a)}</div><div class="aerr" id="aerr"></div>`;
    dock = `<div class="ftakes">${it.options.map((w, k) => `<div class="opt ftake" data-ans="${esc(w)}" role="button" tabindex="0"><span class="kbd">${k + 1}</span><button class="pb tplay" data-tk="${k}" title="play">${I.play}</button><span class="fw">${wave(strh(it.g.a[k].f) * 1000 | 0, 40, 30)}</span><span class="fl">${D.answered ? emphA(it.g.a[k]) : `<span class="faint">${k + 1}</span>`}</span></div>`).join('')}</div>`;
  } else if (m === 'record') {
    stage = `<div class="w" style="font-size:52px;line-height:1">${esc(it.target)}</div>${sketchesFor(it, null).replace('class="sketches"', 'class="sketches rec-sk"')}<div class="lanes">
        <div class="lane ref"><div class="lane-h"><span class="nm">${I.play.replace('<svg', '<svg width="10" height="10"')}</span><span class="faint" id="refSpk"></span></div><div class="wwrap" id="refW">${wave(strh(it.target) * 1000 | 0)}<span class="ph"></span></div></div>
        <div class="lane usr" id="usrLane"><div class="lane-h"><span class="nm">${I.record.replace('<svg', '<svg width="13" height="13"')}</span><span class="live"><span class="recdot"></span><span id="rt">0.0s</span></span></div><div class="wwrap" id="usrW"><span class="empty">${I.record.replace('<svg', '<svg width="18" height="18"')}</span><span class="ph"></span></div></div></div><div class="aerr" id="aerr"></div>`;
    dock = `<div class="recrow"><button class="btn lg" id="bp" title="space">${I.play.replace('<svg', '<svg width="12" height="12"')}<span class="kbd">space</span></button><button class="btn lg rec" id="recb" title="R"><span class="dotr"></span><span class="kbd">R</span></button><button class="btn lg" id="both" disabled title="P">${I.play.replace('<svg', '<svg width="12" height="12"')}${I.play.replace('<svg', '<svg width="12" height="12"')}<span class="kbd">P</span></button></div>`;
  }
  const keys = m === 'record' ? 'space · R · P · 1 2 3' : m === 'axb' ? 'space · 1 2 · ↵' : m === 'focus' || m === 'focusq' ? 'space · 1 2 3 · ↵' : m === 'write' ? 'space · ↵' : `space · 1–${it.options.length} · ↵ · esc`;
  root.innerHTML = `<div class="d-top"><button class="d-x" id="dx" title="esc">${I.x}</button><div class="d-title"><span class="t">${esc(drillTitle())}</span><span class="m">${esc(sub)}</span></div><span class="d-count" title="${keys}">${D.k + 1}/${D.items.length}</span></div>
    <div class="pips">${pipsHTML()}</div>
    ${D.mixed ? `<div class="banner mixb" title="mixed round · unfinished pair × dialect cells"><i class="mixdot"></i><b>Mixed</b><span class="num">${D.mixed.size}</span><span class="faint">/ ${D.mixed.left}</span></div>` : ''}
    ${S.dbDown ? `<div class="banner" title="The database is not reachable">${I.warn.replace(' width="22" height="22"', '')} Results are not being saved</div>` : ''}
    <div class="stage" id="stage">${stage}</div>
    <div class="dock">${dock}<div id="rev"></div></div>`;
  bindDrill();
  idleViz();
  if (D.answered) { if (m !== 'record' && m !== 'write') markOpts(); showReveal(); } else if (S.autoplay && m !== 'record') setTimeout(() => { if (S.view === 'drill' && D && D.items[D.k] === it) replay(true); }, 280);
  if (m === 'write' && !D.answered) setTimeout(() => { const i = $('#win'); i && i.focus(); }, 60);
}
const replay = auto => D.mode === 'axb' ? playAXB(null, auto) : D.mode === 'focus' ? playQA(null, auto) : playTake(D.items[D.k].take, $('#bp'), auto);
async function playQA(only, auto) {
  const it = D.items[D.k];
  for (const L of only !== undefined && only !== null ? [only] : ['q', 0, 1, 2]) {
    if (!D || D.mode !== 'focus' || S.view !== 'drill') return;
    $$('.ftake').forEach((t, k) => t.classList.toggle('on', k === L));
    const fq = $('.fq'); if (fq) fq.classList.toggle('on', L === 'q');
    await playTake(L === 'q' ? it.tq : it.takes[L], L === 'q' ? $('#bp') : $(`[data-tk="${L}"]`), auto); await new Promise(r => setTimeout(r, 450));
  }
  $$('.ftake').forEach(t => t.classList.remove('on')); const fq = $('.fq'); if (fq) fq.classList.remove('on');
}
async function playAXB(only, auto) {
  const it = D.items[D.k];
  for (const L of only ? [only] : ['A','B','X']) {
    if (!D || D.mode !== 'axb' || S.view !== 'drill') return;
    $$('.axt').forEach(t => t.classList.toggle('on', t.dataset.axt === L));
    await playTake(it[L], null, auto); await new Promise(r => setTimeout(r, 360));
  }
  $$('.axt').forEach(t => t.classList.remove('on'));
}
function audioFailed(take, err, auto) {
  const why = (err && (err.message || err.name)) || 'unknown';
  console.warn('Øre audio failed', take && take.f, err);
  if (auto) { toast(`${I.big.replace('<svg', '<svg width="12" height="12" style="vertical-align:-1px"')} &nbsp;tap to play`); return; }
  const box = S.view === 'drill' ? $('#aerr') : null;
  if (!box) { toast(`Audio failed · ${esc(why)}`); return; }
  box.innerHTML = `<div class="audio-err"><span class="ic">${I.warn}</span><span class="mono" title="${esc(take.f)}">${esc(why)}</span><div style="display:flex;gap:8px"><button class="btn" id="retry" title="Retry">${I.replay.replace('<svg', '<svg width="14" height="14"')}</button><button class="btn primary" id="skip" title="Skip (↵)">${I.chev}<span class="kbd">↵</span></button></div></div>`;
  const wordItem = !(D.mode === 'focus' || D.mode === 'focusq' || D.mode === 'axb');
  $('#retry').onclick = () => { box.innerHTML = ''; if (wordItem) D.items[D.k].take = takeFor(D.items[D.k].target, D.items[D.k].take); replay(); };
  /* Skip drops the item from the round: nothing is stored for it (spec
     "Missing file") and the round moves on to the next item. */
  $('#skip').onclick = () => { box.innerHTML = ''; stopAudio(); D.items.splice(D.k, 1); D.res.splice(D.k, 1); if (!D.items.length) return go('home'); if (D.k >= D.items.length) return go('summary'); renderItem(); };
}
function answer(val) {
  if (D.answered) return;
  const it = D.items[D.k];
  let ok, chosen;
  if (D.mode === 'axb') { ok = val === it.ansAB; chosen = val === 'A' ? it.pair[0] : it.pair[1]; }
  else if (D.mode === 'write') { chosen = val.trim(); ok = chosen.toLowerCase() === it.target.toLowerCase(); }
  else { chosen = val; ok = val === it.target; }
  D.res[D.k] = { ok, chosen, val, target: it.target, pair: it.pair, take: it.take, ex: it.ex };
  /* Focus answers are take indices; the summary and the stored row name the stressed words */
  if (D.mode === 'focus') Object.assign(D.res[D.k], { target: it.g.a[+it.target].w, chosen: it.g.a[+val].w });
  D.answered = true;
  saveAnswer(D.k);
  credit(it, D.mode, ok, playedD(it));
  if (D.mode === 'tone' || D.mode === 'focus' || D.mode === 'focusq') { renderItem(); return; }
  markOpts();
  if (D.mode === 'write') { const inp = $('#win'); inp.classList.add(ok ? 'right' : 'wrong'); inp.readOnly = true; }
  $('.pips').innerHTML = pipsHTML();
  showReveal();
}
function markOpts() {
  const it = D.items[D.k], r = D.res[D.k]; if (!r) return;
  $$('.opt').forEach(b => {
    const a = b.dataset.ans, mine = a === r.val, isT = D.mode === 'axb' ? a === it.ansAB : a === it.target;
    b.classList.add(isT ? 'right' : mine ? 'wrong' : 'dimmed');
    if (isT || mine) b.insertAdjacentHTML('beforeend', `<span class="mark">${isT ? '✓' : '✕'}</span>`);
  });
}
function lcsDiff(a, b) {
  a = [...a]; b = [...b]; const n = a.length, m = b.length, T = Array.from({ length: n + 1 }, () => Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) T[i][j] = a[i].toLowerCase() === b[j].toLowerCase() ? T[i + 1][j + 1] + 1 : Math.max(T[i + 1][j], T[i][j + 1]);
  const ops = []; let i = 0, j = 0;
  while (i < n && j < m) { if (a[i].toLowerCase() === b[j].toLowerCase()) { ops.push(['=', a[i], b[j]]); i++; j++; } else if (T[i + 1][j] >= T[i][j + 1]) { ops.push(['-', a[i]]); i++; } else { ops.push(['+', b[j]]); j++; } }
  while (i < n) ops.push(['-', a[i++]]); while (j < m) ops.push(['+', b[j++]]);
  return ops;
}
const voiceChips = t => !t ? '' : `<span class="chip" title="${esc(t.f)}">${esc(t.d)} ${t.sex === 'F' ? '♀' : '♂'}</span>${t.fb ? `<span class="chip" title="No ${esc(S.dialect)} take — Oslo played">→ Oslo</span>` : ''}`;
/* contour sketches after every answer in Word accent / Stress sets (contrast and cluster words have no patterns) */
function sketchesFor(it, r) {
  const k = (it.ex || D.poolEx).k;
  if (!(k === 'wa' || k === 'st') || D.mode === 'tone' || D.mode === 'focus') return '';
  const ws = D.mode === 'record' ? [it.target]
    : D.mode === 'identify' && it.options.length > 2 ? [it.target].concat(r && !r.ok ? [r.chosen] : []) : it.pair;
  const st = k === 'st';
  return `<div class="sketches">${ws.map(w => { const [tp, sp] = TP[w] || ['', ''];
    const col = st ? (w === it.target ? 'var(--accent)' : 'var(--weak)') : isT1(tp) ? 'var(--accent)' : 'var(--weak)';
    return `<button class="sk1 ${w === it.target ? 't' : ''}" data-play="${esc(w)}" title="${st ? stressLabel(sp) : toneLabel(tp)}">${contour(st ? '' : tp, sp, { w:200, h:86, mode: st ? 'stress' : null, color: col, labels: true, word: w })}<span class="lab">${st ? stressLabel(sp).replace('Stress on ', 'ˈ ').replace(' syllable', '') : isT1(tp) ? 'Tone 1' : 'Tone 2'}</span></button>`; }).join('')}</div>`;
}
function showReveal() {
  const it = D.items[D.k], r = D.res[D.k], rev = $('#rev'), last = D.k === D.items.length - 1;
  if (D.mode === 'record') { if (D.recorded === D.k) showGrades(); return; }
  const next = `<button class="btn primary lg next" id="nextb">${last ? '✓' : I.chev}<span class="kbd">↵</span></button>`;
  const cmp = D.mode === 'focusq'
    ? `<div class="compare"><button class="cbtn t" data-play="${esc(aKey(it.a))}"><span class="pb">${I.play}</span>${emphA(it.a)}</button></div>`
    : D.mode === 'focus'
    ? `<div class="compare"><button class="cbtn" data-play="${esc(it.q)}"><span class="pb">${I.play}</span>${esc(it.q)}</button></div>`
    : `<div class="compare">${it.pair.map(w => `<button class="cbtn ${w === it.target ? 't' : ''}" data-play="${esc(w)}"><span class="pb">${I.play}</span>${esc(w)}</button>`).join('')}</div>`;
  const ok = r.ok, vi = `<span class="vi">${ok ? '✓' : '✕'}</span>`;
  const wrong = ok ? '' : `<span class="ne">≠</span><s class="w">${esc(r.chosen)}</s>`;
  let v;
  if (D.mode === 'axb') {
    const x = $('[data-w="X"]'); if (x) { x.textContent = it.target; x.closest('.axt').classList.add(ok ? 'good' : 'badx'); }
    ['A','X','B'].forEach(L => { const t = it[L], s2 = $(`[data-s="${L}"]`); if (s2) s2.textContent = t ? `${t.d} ${t.sex === 'F' ? '♀' : '♂'}` : ''; });
    v = `<div class="verdict ${ok ? 'ok' : 'bad'}">${vi}<span class="w">${esc(it.target)}</span>${wrong}</div><div class="meta">${voiceChips(it.X)}</div>${cmp}`;
  } else if (D.mode === 'write') {
    const ops = lcsDiff(r.chosen, it.target);
    const typed = ops.filter(o => o[0] !== '+').map(o => o[0] === '-' ? `<span class="del">${esc(o[1])}</span>` : esc(o[1])).join('') || '—';
    const exp = ops.filter(o => o[0] !== '-').map(o => o[0] === '+' ? `<span class="ins">${esc(o[1])}</span>` : esc(o[2])).join('');
    /* typed the pair partner: named as the wrong pick, the same ≠ as Identify */
    const partner = !ok && it.pair.find(w => w !== it.target && w.toLowerCase() === r.chosen.toLowerCase());
    v = `<div class="verdict ${ok ? 'ok' : 'bad'}">${vi}<span class="w">${esc(it.target)}</span>${partner ? `<span class="ne">≠</span><s class="w">${esc(partner)}</s>` : ''}</div>${ok ? '' : `<div style="grid-column:1"><div class="diff"><span class="lab">${I.write.replace('<svg', '<svg width="12" height="12"')}</span><span>${typed}</span><span class="lab">${I.play.replace('<svg', '<svg width="10" height="10"')}</span><span>${exp}</span></div></div>`}<div class="meta">${voiceChips(it.take)}</div>${cmp}`;
  } else v = `<div class="verdict ${ok ? 'ok' : 'bad'}">${vi}<span class="w">${esc(r.target)}</span>${wrong}</div><div class="meta">${voiceChips(D.mode === 'focus' ? it.tq : it.take)}</div>${cmp}`;
  rev.innerHTML = `<div class="reveal">${v}${next}${sketchesFor(it, r)}</div>`;
  $('#nextb').onclick = nextItem;
  $$('[data-play]', rev).forEach(b => b.onclick = () => playWord(b.dataset.play, b.querySelector('.pb')));
  if (S.dev === 'phone') rev.scrollIntoView({ block: 'end', behavior: RM ? 'auto' : 'smooth' });
}
function nextItem() { if (!D.answered) return; if (D.k < D.items.length - 1) { D.k++; renderItem(); } else { go('summary'); setTimeout(() => { refreshProgress(); loadCells().then(loadPath); }, 400); } }
function bindDrill() {
  $('#dx').onclick = () => D.label ? go('home') : go('detail', { ex: D.ex.i });
  const bp = $('#bp'); if (bp) bp.onclick = () => replay();
  $$('.opt').forEach(b => b.onclick = () => answer(b.dataset.ans));
  $$('[data-axt]').forEach(b => b.onclick = () => b.dataset.axt === 'X' ? playAXB() : playAXB(b.dataset.axt));
  $$('[data-tk]').forEach(b => b.onclick = ev => { ev.stopPropagation(); playQA(+b.dataset.tk); });
  $$('[data-qp]').forEach(b => b.onclick = ev => { ev.stopPropagation(); playWord(b.dataset.qp, b); });
  $$('#stage [data-play]').forEach(b => b.onclick = () => playWord(b.dataset.play));
  const wf = $('#wform'); if (wf) wf.onsubmit = ev => { ev.preventDefault(); if (D.answered) nextItem(); else answer($('#win').value); };
  $$('[data-letter]').forEach(b => b.onclick = () => { const i = $('#win'); if (i.readOnly) return; i.value += b.dataset.letter; i.focus(); });
  if (D.mode === 'record') {
    const it = D.items[D.k]; $('#refSpk').textContent = it.take ? `${it.take.d} · ${it.take.sex === 'F' ? 'female' : 'male'}` : '';
    bp.onclick = () => sweep($('#refW'), refMs(it), () => playTake(it.take));
    $('#recb').onclick = toggleRec; $('#both').onclick = playBoth;
    /* the reference lane shows the real take's envelope once it is decoded */
    if (it.take) decode(it.take).then(buf => { const w = $('#refW'); if (w && D && D.items[D.k] === it) w.innerHTML = waveFrom(peaks(buf)) + '<span class="ph"></span>'; }).catch(() => {});
  }
}
const refMs = it => { const b = it.take && BUF[it.take.u]; return b ? Math.round(b.duration * 1000) : 650; };
function sweep(w, ms, fn) {
  const ph = w.querySelector('.ph'); w.classList.add('playing'); ph.style.transition = 'none'; ph.style.left = '0';
  requestAnimationFrame(() => requestAnimationFrame(() => { ph.style.transition = `left ${ms}ms linear`; ph.style.left = 'calc(100% - 2px)'; }));
  return Promise.all([fn ? fn() : 0, new Promise(r => setTimeout(r, ms))]).then(() => w.classList.remove('playing'));
}
/* Record & compare. The mockup faked the microphone; here it is real:
   MediaRecorder captures the take, an analyser on the mic draws the live
   lane, and the take is decoded and played back in the browser only — it
   is never uploaded (design §8); only the self-grade is stored. */
let recOn = false, REC = null;
const REC_MAX = 4;   /* seconds; a word or a short sentence */
async function toggleRec() {
  const lane = $('#usrLane'), w = $('#usrW'), b = $('#recb');
  if (!lane) return;
  if (!recOn) {
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (e) { toast(`${I.record.replace('<svg', '<svg width="13" height="13" style="vertical-align:-2px"')} &nbsp;${esc(e.message || e.name || 'microphone unavailable')}`); return; }
    if (S.view !== 'drill' || !$('#usrLane')) { stream.getTracks().forEach(t => t.stop()); return; }
    const chunks = [], rec = new MediaRecorder(stream), levels = [];
    const c = actx(); let src = null, an = null, data = null;
    if (c) { src = c.createMediaStreamSource(stream); an = c.createAnalyser(); an.fftSize = 512; src.connect(an); data = new Uint8Array(an.fftSize); }
    REC = { rec, stream, chunks, levels, k: D.k };
    rec.ondataavailable = ev => { if (ev.data && ev.data.size) chunks.push(ev.data); };
    rec.onstop = () => recorded(REC && REC.rec === rec ? REC : { rec, stream, chunks, levels, k: D.k });
    rec.start();
    recOn = true; lane.classList.add('recording'); b.classList.add('armed'); b.innerHTML = '<span class="dotr"></span>Stop<span class="kbd">R</span>';
    let t = 0;
    window.__rec = setInterval(() => {
      t += .1; const rt = $('#rt'); if (rt) rt.textContent = t.toFixed(1) + 's';
      if (an) { an.getByteTimeDomainData(data); let sum = 0; for (let i = 0; i < data.length; i++) { const v = (data[i] - 128) / 128; sum += v * v; } levels.push(Math.min(1, Math.sqrt(sum / data.length) * 4)); }
      const ww = $('#usrW'); if (ww) ww.innerHTML = waveFrom(levels, 72, 70, 'var(--usr)', Math.min(1, t / REC_MAX)) + '<span class="ph"></span>';
      if (t >= REC_MAX) toggleRec();
    }, 100);
  } else {
    recOn = false; clearInterval(window.__rec); lane.classList.remove('recording'); b.classList.remove('armed'); b.innerHTML = '<span class="dotr"></span>Again<span class="kbd">R</span>';
    if (REC && REC.rec.state !== 'inactive') REC.rec.stop();
  }
}
async function recorded(R) {
  R.stream.getTracks().forEach(t => t.stop());
  if (!D || D.k !== R.k || S.view !== 'drill') return;
  const blob = new Blob(R.chunks, { type: R.rec.mimeType || 'audio/webm' });
  let buf = null;
  try { const c = actx(); if (c) buf = await new Promise((res, rej) => { blob.arrayBuffer().then(ab => { const p = c.decodeAudioData(ab, res, rej); if (p && p.then) p.then(res, rej); }, rej); }); } catch (e) { console.warn('Øre: own take not decodable', e); }
  D.userTake = { buf, url: URL.createObjectURL(blob) };
  const w = $('#usrW'); if (w) w.innerHTML = waveFrom(buf ? peaks(buf) : R.levels, 72, 70, 'var(--usr)') + '<span class="ph"></span>';
  $('#both').disabled = false; $('#both').classList.add('primary');
  D.recorded = D.k; showGrades(); playBoth();
}
function playUser() {
  const u = D && D.userTake; if (!u) return Promise.resolve();
  return new Promise(res => {
    stopAudio();
    if (u.buf && AC && AC.state === 'running') { const src = AC.createBufferSource(); src.buffer = u.buf; src.connect(AN); SRC = src; S.playing = true; src.onended = () => { if (SRC === src) SRC = null; S.playing = false; res(); }; src.start(); return; }
    const a = new Audio(u.url); EL = a; a.onended = res; a.onerror = res; const p = a.play(); if (p && p.catch) p.catch(res);
  });
}
async function playBoth() {
  const it = D.items[D.k];
  await sweep($('#refW'), refMs(it), () => playTake(it.take));
  await new Promise(r => setTimeout(r, 220));
  if (!$('#usrW')) return;
  await sweep($('#usrW'), D.userTake && D.userTake.buf ? Math.round(D.userTake.buf.duration * 1000) : 900, playUser);
}
const GRADES = [['✕', 'miss'], ['≈', 'close'], ['✓', 'match']];
function showGrades() {
  const it = D.items[D.k];
  $('#rev').innerHTML = `<div class="reveal grades-card"><div class="grades">${GRADES.map(([g, l], k) => `<button class="grade g${k}" data-grade="${k}" title="${l}"><span class="kbd">${k + 1}</span><span class="gi">${g}</span><span class="gl">${l}</span></button>`).join('')}</div></div>`;
  $$('[data-grade]').forEach(b => b.onclick = () => grade(+b.dataset.grade));
  $$('#rev [data-play]').forEach(b => b.onclick = () => playWord(b.dataset.play));
}
function grade(g) {
  if (D.recorded !== D.k || D.res[D.k]) return;
  const it = D.items[D.k];
  D.res[D.k] = { ok: g === 2, grade: g, rec: true, target: it.target, pair: it.pair, take: it.take, ex: it.ex };
  D.answered = true; $('.pips').innerHTML = pipsHTML();
  saveAnswer(D.k);
  $$('[data-grade]').forEach(b => b.classList.toggle('picked', +b.dataset.grade === g));
  setTimeout(nextItem, 240);
}

/* =======================================================================
   SUMMARY
   ======================================================================= */
function summary() {
  if (!D) return homeA();
  const n = D.items.length, rec = D.mode === 'record';
  const ok = D.res.filter(r => r && r.ok).length, misses = D.res.map((r, k) => ({ r, k })).filter(x => x.r && !x.r.ok);
  const score = rec ? Math.round(D.res.reduce((s2, r) => s2 + (r ? r.grade : 0), 0) / (2 * n) * 100) : Math.round(ok / n * 100);
  /* against the average before this round: the exercise's accuracy, or the Pronunciation line for self-grades */
  const prev = D.label || D.mixed ? null : rec ? (D.prevPron === undefined ? null : D.prevPron) : (D.prevAcc === undefined ? null : D.prevAcc);
  const replayBtns = (r, k) => D.mode === 'focusq' ? `<button class="cbtn t" data-play="${esc(r.pair[0])}"><span class="pb">${I.play}</span>${emphA(D.items[k].a)}</button>` : D.mode === 'focus' ? `<button class="cbtn" data-play="${esc(r.pair[0])}"><span class="pb">${I.play}</span>${esc(r.pair[0])}</button><button class="cbtn t" data-play="${esc(aKey(D.items[k].g.a[+D.items[k].target]))}"><span class="pb">${I.play}</span>${emphA(D.items[k].g.a[+D.items[k].target])}</button>` : r.pair.map(w => `<button class="cbtn ${w === r.target ? 't' : ''}" data-play="${esc(w)}"><span class="pb">${I.play}</span>${esc(w)}</button>`).join('');
  const rows = rec
    ? D.res.map((r, k) => !r ? '' : `<div class="miss-row"><span class="n">${String(k + 1).padStart(2, '0')}</span><div class="wh"><span class="gtag g${r.grade}" title="${GRADES[r.grade][1]}">${GRADES[r.grade][0]}</span><span class="w">${esc(r.target)}</span></div><div class="pl"><button class="cbtn" data-play="${esc(r.target)}"><span class="pb">${I.play}</span>${esc(r.target)}</button></div></div>`).join('')
    : misses.map(({ r, k }) => `<div class="miss-row"><span class="n">${String(k + 1).padStart(2, '0')}</span><div class="wh"><span class="w">${esc(r.target)}</span><span class="ne">≠</span><s class="w">${esc(r.chosen || '—')}</s><span class="chip" style="margin-left:10px" title="${r.take ? esc(r.take.f) : ''}">${r.take ? `${esc(r.take.d)} ${r.take.sex === 'F' ? '♀' : '♂'}` : ''}</span></div><div class="pl">${replayBtns(r, k)}</div></div>`).join('');
  const bar = D.res.map((r, k) => `<i class="${!r ? '' : rec ? ['bad','mid','ok'][r.grade] : r.ok ? 'ok' : 'bad'}">${k + 1}</i>`).join('');
  return `<div class="wrap narrow"><button class="back" data-back-ex title="Back">${I.back}</button>
    <div class="sum-hero">${ring(score, 136, 9, rec ? `${score}%` : `${ok}/${n}`)}<div><div class="eyebrow">${MODES[D.mode].name} · <span class="ipa" style="text-transform:none;letter-spacing:0;font-size:14px">${esc(D.label || drillTitle())}</span></div>
      <div class="sum-delta">${rec ? GRADES.map(([g], k) => `<span class="gcount g${k}">${g} ${D.res.filter(r => r && r.grade === k).length}</span>`).join('') : `${score}%`}${prev !== null ? `<span class="${score - prev >= 0 ? 'up' : 'dn'}">${score - prev >= 0 ? '▲' : '▼'} ${Math.abs(score - prev)}</span>` : ''}</div><div class="sum-bar ${n > 20 ? 'many' : ''}">${bar}</div></div></div>
    ${rec ? `<div class="card"><div class="card-h"><h2>Takes</h2><span class="sub">${n}</span></div>${rows}</div>` : !misses.length ? `<div class="card"><div class="allgood"><span class="ic">✓</span></div></div>` : `<div class="card"><div class="card-h"><h2>Missed</h2><span class="sub">${misses.length}</span></div>${rows}</div>`}
    ${D.mixed || (D.newDone && D.newDone.length) ? `<div class="card"><div class="card-h"><h2>Done</h2><span class="sub">${(D.newDone || []).length}</span>${D.mixed ? `<span class="sp"></span><span class="chip"><i class="mixdot"></i>${remainingLeft()} left</span>` : ''}</div>${(D.newDone || []).length ? (D.newDone || []).map(x => `<div class="done-row"><span class="w">${esc(itemLabel(x.e, x.pi))}</span><span class="mi3" title="${MODES[x.mode].name}">${I[MODES[x.mode].icon]}</span><span class="chip">${x.d}</span><span class="dn-ck">✓</span>${dstrip(DIAL.map(d => pairPct(x.e, x.pi, d)), 'sm')}</div>`).join('') : '<div class="allgood" style="padding:12px"><span class="faint">—</span></div>'}</div>` : ''}
    <div class="sum-acts">${misses.length ? `<button class="btn primary lg" id="againMiss">${I.replay} Misses<span class="kbd">M</span></button>` : ''}<button class="btn lg ${misses.length ? '' : 'primary'}" id="again">${I.replay} Again<span class="kbd">↵</span></button><button class="btn lg ghost" id="nextex">Next exercise${I.chev}</button><button class="btn lg ghost" id="tomode" title="Modes">${I.axb}</button></div></div>`;
}
/* unfinished (item × dialect) cells of this round's exercise and mode */
function remainingLeft() { const e = D.poolEx; let n = 0; itemsOf(e).forEach((p, pi) => { const av = availD(e, pi); DIAL.forEach((d, k) => { if (av[k] && cell(e, pi, D.mode, d).s < 3) n++; }); }); return n; }

/* =======================================================================
   PROGRESS — weak contrasts + history
   ======================================================================= */
const emptyArt = `<svg class="art" viewBox="0 0 120 70"><path d="M8 50c14 0 18-30 34-30s18 30 34 30 18-22 36-22" fill="none" stroke="var(--line-strong)" stroke-width="3" stroke-linecap="round" stroke-dasharray="2 7"/><circle cx="42" cy="20" r="5" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="2"/></svg>`;
function progress() {
  const tabs = `<div class="tabs" role="tablist"><button data-ptab="weak" aria-selected="${S.ptab === 'weak'}">Weak pairs</button><button data-ptab="dialect" aria-selected="${S.ptab === 'dialect'}">By dialect</button><button data-ptab="history" aria-selected="${S.ptab === 'history'}">History</button></div>`;
  const head = `<h1>Progress</h1>${tabs}`;
  if (S.ptab === 'history') return `<div class="wrap narrow">${head}${historyHTML()}</div>`;
  if (S.ptab === 'dialect') return `<div class="wrap">${head}${byDialectHTML()}</div>`;
  if (S.fresh) return `<div class="wrap">${head}<div class="card"><div class="empty-state">${emptyArt}<button class="btn primary" style="margin-top:6px" data-start="${byTitle('pʰ - b initial').i}" data-mode="identify">${I.big.replace('<svg', '<svg width="13" height="13"')} L1</button></div></div></div>`;
  const kindOf = w => w.e.k === 'v' ? 'v' : w.e.k === 'c' ? 'c' : 'p';
  const rows = WEAK.filter(w => S.wfilter === 'all' || kindOf(w) === S.wfilter);
  /* the pair's last ten results, oldest first; a miss is the filled dot */
  const dots = w => Array.from({ length: 10 }, (_, k) => { const r = w.last[w.last.length - 10 + k]; return `<i class="${r === false ? 'b' : ''}"></i>`; }).join('');
  const list = rows.map((w, k) => `<div class="wk-row"><span class="rk">${String(k + 1).padStart(2, '0')}</span><div><div class="pw">${esc(w.a)}<i>vs</i>${esc(w.b)}</div><div class="pc">${isSeg(w.e) ? `<span class="ipa">${esc(w.e.a)} vs ${esc(w.e.b)}</span>${w.e.pos ? ' · ' + w.e.pos : ''}` : esc(w.e.t)} · L${w.e.L}</div></div>
    <div class="mr"><span class="dots" title="last 10">${dots(w)}</span><span title="missed · usually heard as"><b style="color:var(--text)">${w.miss}%</b> → <span class="w">${esc(w.heard)}</span></span></div>
    <div class="act"><button class="iconbtn" data-play="${esc(w.a)}" title="${esc(w.a)}"><span class="pb" style="width:auto;height:auto;background:none;color:inherit">${I.play}</span></button><button class="iconbtn" data-weak="${w.k}" title="Drill">${I.chev}</button></div></div>`).join('');
  /* played ↓ · chosen →, from api/v1/progress (vowel contrasts whose words the spelling orients) */
  const CF = (PROG && PROG.confusion) || { sounds: [], cells: {} };
  const mxS = ['iː','ɪ','yː','ʏ','ʉː','ʉ','øː','œ'];   /* the mockup's fixed grid; unanswered cells stay empty */
  const cell = (r, c) => { if (r === c) return `<span class="c diag"></span>`; const v = CF.cells[`${r}|${c}`] || 0;
    return `<span class="c" style="background:color-mix(in oklab, var(--weak) ${Math.min(90, v * 1.7)}%, var(--surface-2));color:${v > 30 ? '#fff' : 'var(--muted)'}" title="${r} → ${c}: ${v}%">${v >= 10 ? v : ''}</span>`; };
  const mx = `<div class="mx" style="grid-template-columns:26px repeat(${mxS.length}, 1fr)"><span class="h" title="played ↓ · chosen →">↘</span>${mxS.map(s => `<span class="h">${s}</span>`).join('')}${mxS.map(r => `<span class="h" style="text-align:left">${r}</span>` + mxS.map(c => cell(r, c)).join('')).join('')}</div>`;
  const BT = (PROG && PROG.bytype) || {};
  const stand = [['v','Vowels'],['c','Consonants'],['cl','Clusters'],['wa','Word accent'],['st','Stress'],['in','Intonation']].map(([k, l]) => { const xs = IDX.filter(e => e.k === k), t = BT[k] || {}, a = t.acc === undefined ? null : t.acc, pr = t.practised || 0; return `<div class="r"><span>${l} <span class="faint" style="font-size:12px">${pr}/${xs.length}</span></span><span class="num" style="font-weight:600">${a === null ? '—' : a + '%'}</span><span class="bar"><i style="width:${pr / Math.max(1, xs.length) * 100}%;opacity:${a === null ? .3 : .45 + (a - 50) / 100}"></i></span></div>`; }).join('')
    + (() => { const p = BT.pron; if (S.fresh || !p || !p.n) return ''; const w = g => Math.round(p['g' + g] / p.n * 100); return `<div class="r" title="Record & compare · self-graded"><span>${I.record.replace('<svg', '<svg width="13" height="13" style="vertical-align:-2px;margin-right:4px"')}Pronunciation <span class="faint" style="font-size:12px">${p.n}</span></span><span class="num" style="font-weight:600">${p.acc}%</span><span class="grbar"><i class="g2" style="width:${w(2)}%" title="✓ ${p.g2}"></i><i class="g1" style="width:${w(1)}%" title="≈ ${p.g1}"></i><i class="g0" style="width:${w(0)}%" title="✕ ${p.g0}"></i></span></div>`; })();
  return `<div class="wrap">${head}<div class="wk-grid"><div class="card">
      <div class="card-h"><span class="seg" role="radiogroup" id="wfilt">${[['all','All'],['v','Vowels'],['c','Consonants'],['p','Prosody']].map(([v, l]) => `<button role="radio" data-v="${v}" aria-checked="${S.wfilter === v}">${l}</button>`).join('')}</span><span class="sp"></span><button class="btn primary" id="drillweak" title="Drill these">${I.bolt}<span class="kbd">↵</span></button></div>
      ${list || `<div class="empty-state">${emptyArt}</div>`}</div>
    <div><div class="card"><div class="card-h"><h2>By type</h2></div><div class="standing">${stand}</div></div>
      <div class="card"><div class="card-h"><h2>Confusions</h2></div>${mx}</div></div></div></div>`;
}
const CATS = [['v', 'Vowels'], ['c', 'Consonants'], ['cl', 'Clusters'], ['wa', 'Word accent'], ['st', 'Stress'], ['in', 'Intonation']];
function pcell(v, extra = '') { return v === 'na' ? `<span class="pc na" title="N/A">—</span>` : `<span class="pc" style="--p:${v}%" ${extra}>${v}</span>`; }
function byDialectHTML() {
  const rows = DIAL.map(d => `<button class="pm-dl ${!S.mixed && S.dialect === d ? 'on' : ''}" data-dsel2="${d}"><span>${d}</span><span class="faint">${VOICE[d] === 'male' ? '♂' : '♀'}</span></button>` + CATS.map(([k]) => pcell(kindPctD(k, d))).join('') + pcell(dialectPct(d))).join('');
  const all = `<span class="pm-dl tot"><span>All</span></span>` + CATS.map(([k]) => pcell(kindPctAll(k))).join('') + pcell(allPct());
  const matrix = `<div class="card"><div class="card-h"><h2>Dialect × type</h2></div><div class="pmx"><span></span>${CATS.map(([, l]) => `<span class="h">${l}</span>`).join('')}<span class="h">Σ</span>${rows}${all}</div></div>`;
  // roll-up: sound → pairs → modes × dialects
  const s = S.rsel || 'yː', ex = contrastsOf(s), plist = ex.flatMap(e => itemsOf(e).map((p, pi) => ({ e, pi, v: pairPctCur(e, pi) }))).filter(x => x.v !== 'na');
  plist.sort((a, b) => b.v - a.v);
  const open = S.ropen || (plist[0] ? plist[0].e.i + ':' + plist[0].pi : '');
  const sel = ['iː', 'ɪ', 'yː', 'ʏ', 'ʉː', 'øː', 'œ', 'æi'].map(x => `<button class="sc inline-sc ${x === s ? 'sel' : ''}" data-rsel="${x}" style="--m:${(typeof soundAcc(x) !== 'number' ? 0 : soundAcc(x) / 100).toFixed(2)}">${x}</button>`).join('');
  const prows = plist.slice(0, 10).map(x => { const key = x.e.i + ':' + x.pi;
    return `<div class="ru-p ${key === open ? 'open' : ''}"><button class="ru-ph" data-ropen="${key}"><span class="w">${esc(itemLabel(x.e, x.pi))}</span><span class="faint ipa" style="font-size:13px">${esc(exPlain(x.e))}</span><span class="bar"><i style="width:${x.v}%"></i></span><span class="num">${x.v}%</span></button>${key === open ? `<div class="ru-body">${dialMatrix(x.e, x.pi)}</div>` : ''}</div>`; }).join('');
  const rollup = `<div class="card"><div class="card-h"><h2>Roll-up</h2><span class="sp"></span><span class="ru-chain faint"><span class="ipa">${esc(s)}</span> → ${plist.length} pairs → ${PM(ex[0] || IDX[0]).length} modes × ${S.mixed ? 'dialects' : S.dialect}</span></div>
    <div class="ru-top"><div class="ru-sel inline">${sel}</div>${ring(soundAcc(s), 64, 6)}</div><div class="ru-list">${prows}</div>${plist.length > 10 ? `<p class="faint" style="font-size:12px;margin:10px 0 0">+${plist.length - 10}</p>` : ''}</div>`;
  return `<div class="wk-grid bd-grid">${matrix}${rollup}</div>`;
}
function dayLabel(d) {
  const day = x => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime(), now = new Date();
  const diff = Math.round((day(now) - day(d)) / 864e5);
  return diff === 0 ? 'Today' : diff === 1 ? 'Yesterday' : d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }).replace(',', '');
}
function historyHTML() {
  if (S.fresh) return `<div class="card"><div class="empty-state">${emptyArt}</div></div>`;
  const H = (PROG && PROG.history) || { rounds: [], answers: 0 };
  const byDay = new Map();
  H.rounds.forEach(h => { const d = new Date(h.at), k = dayLabel(d); if (!byDay.has(k)) byDay.set(k, []); byDay.get(k).push(h); });
  const days = [...byDay.entries()];
  const perDay = {}; H.rounds.forEach(h => { const d = new Date(h.at), k = `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`; perDay[k] = (perDay[k] || 0) + h.n; });
  const counts = Array.from({ length: 30 }, (_, k) => { const d = new Date(); d.setDate(d.getDate() - (29 - k)); return perDay[`${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`] || 0; });
  const mxA = Math.max(1, ...counts);
  const act = counts.map(v => `<i class="${v ? '' : 'z'}" style="height:${v ? 14 + v / mxA * 56 : 4}px" title="${v} answers"></i>`).join('');
  const hm = d => `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
  return `<div class="card"><div class="card-h"><h2>30 days</h2><span class="sp"></span><span class="sub">${H.answers}</span></div><div class="activity">${act}</div></div>
    ${days.map(([d, rows]) => `<div class="hist-day"><div class="eyebrow" style="margin:0 0 8px 4px">${d}</div><div class="card" style="padding:4px 20px">${rows.map(h => { const e = BYID[h.ex]; const title = h.label ? esc(h.label) : !e ? esc(h.ex) : isSeg(e) ? `${esc(e.a)} vs ${esc(e.b)}` : esc(e.t); const sc = h.mode === 'record' ? `${h.n} takes` : `${h.ok}/${h.n}`; return `<div class="hist-row"><span class="tm">${hm(new Date(h.at))}</span><span class="ti">${title}<small>${MODES[h.mode] ? MODES[h.mode].name : esc(h.mode)}</small></span><span class="chip dl">${esc(h.setting || '')}</span><span class="sc2">${sc}</span></div>`; }).join('')}</div></div>`).join('')}`;
}

/* =======================================================================
   SETTINGS
   ======================================================================= */
function settings() {
  const dcards = DIAL.map(d => `<button class="dcard" role="radio" data-dial="${d}" aria-checked="${d === S.dialect}"><b>${d}</b><small>${VOICE[d] === 'male' ? '♂' : '♀'} · ${dialectPct(d) === 'na' ? 'N/A' : dialectPct(d) + '%'}</small></button>`).join('');
  return `<div class="wrap narrow"><h1>Settings</h1>
    <div class="group"><div class="list">
      <div class="srow stack"><span class="copy"><b>Dialect</b><span class="saved" data-saved="dial">✓</span></span><div class="dgrid ${S.mixed ? 'off' : ''}" role="radiogroup" id="dgrid">${dcards}</div></div>
      <button class="srow" data-sw="mixed" title="Random dialect and voice per item"><span class="copy"><b>Mixed speakers</b><span class="saved" data-saved="mixed">✓</span></span><span class="switch" role="switch" aria-checked="${S.mixed}"></span></button>
      <button class="srow" data-sw="autoplay"><span class="copy"><b>Autoplay</b><span class="saved" data-saved="autoplay">✓</span></span><span class="switch" role="switch" aria-checked="${S.autoplay}"></span></button>
      <div class="srow"><span class="copy"><b>Round</b><span class="saved" data-saved="len">✓</span></span><span class="seg" role="radiogroup" id="lenSeg">${[5, 10, 20].map(v => `<button role="radio" data-v="${v}" aria-checked="${S.len === v}">${v}</button>`).join('')}</span></div>
      <div class="srow"><span class="copy"><b>Theme</b><span class="saved" data-saved="theme">✓</span></span><span class="seg" role="radiogroup" id="themeSeg">${['system','light','dark'].map(v => `<button role="radio" data-v="${v}" aria-checked="${S.theme === v}">${v === 'system' ? 'Auto' : v[0].toUpperCase() + v.slice(1)}</button>`).join('')}</span></div>
    </div></div>
    <div class="group shortcuts-g"><div class="card"><div class="shortcuts">${[['Search','⌘K /'],['Replay','space'],['Answer','1 2 3 4'],['Next','↵'],['Record · both','R P'],['Grade take','1 2 3'],['Misses again','M'],['Quit','esc']].map(([l, k]) => `<div><span>${l}</span><span class="k">${k.split(' ').map(x => `<span class="kbd">${x}</span>`).join('')}</span></div>`).join('')}</div></div></div></div>`;
}
const flashSaved = k => { const s = $(`[data-saved="${k}"]`); if (s) { s.classList.add('on'); setTimeout(() => s.classList.remove('on'), 1300); } };
function applyTheme() { if (S.theme === 'system') document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', S.theme); try { localStorage.setItem('ore.theme', S.theme); } catch (e) {} }
/* Settings live server-side (one row, every device). The ✓ flashes once the
   server has stored the value. With the database down the choice still
   applies to this page, and the drill banner says nothing is being saved. */
/* "Results are not being saved" means the DATABASE is gone: a network
   failure, or a 503 in the db guard's "degraded" shape. A catalogue-loading
   503 or a 4xx says nothing about the database and must not raise it. */
async function isDbDown(res) {
  if (res.status !== 503) return false;
  try { const b = await res.clone().json(); return !!b && b.status === 'degraded'; } catch (e) { return false; }
}
async function saveSetting(body, flashKey) {
  let r;
  try { r = await fetch('api/v1/settings', { method: 'PUT', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); }
  catch (e) { console.warn('Øre: setting not saved', e); setDbDown(true); return; }
  if (r.ok) { setDbDown(false); flashSaved(flashKey); return; }
  console.warn('Øre: setting not saved', r.status);
  if (await isDbDown(r)) setDbDown(true);
}

/* =======================================================================
   BINDINGS
   ======================================================================= */
function bind(view) {
  const m = $('#main');
  $$('[data-ex]', m).forEach(b => b.onclick = ev => { ev.stopPropagation(); go('detail', { ex: +b.dataset.ex }); });
  $$('[data-play]', m).forEach(b => b.onclick = ev => { ev.stopPropagation(); playWord(b.dataset.play, b.querySelector('.pb')); });
  $$('[data-start]', m).forEach(b => b.onclick = ev => { if (ev.target.closest('[data-idvar]')) return; startDrill(+b.dataset.start, b.dataset.mode); });
  $$('[data-idvar] span', m).forEach(s => s.onclick = ev => { ev.stopPropagation(); S.idvar = s.dataset.v; $$('[data-idvar] span', m).forEach(x => x.classList.toggle('on', x.dataset.v === S.idvar)); });
  $$('[data-back]', m).forEach(b => b.onclick = () => go('home'));
  $$('[data-step]', m).forEach(b => b.onclick = () => startStep(PATH.steps[+b.dataset.step]));
  $$('[data-pathgo]', m).forEach(b => b.onclick = () => go('path'));
  $$('.prow', m).forEach(r => {
    r.onclick = ev => { if (ev.target.closest('[data-play], [data-more]')) return; selectPair(+r.dataset.pi); };
    /* phone: a long press offers Clear progress */
    let lp; r.onpointerdown = ev => { if (ev.pointerType === 'mouse') return; lp = setTimeout(() => { lp = 'fired'; openPairMenu(r.querySelector('[data-more]'), +r.dataset.pi); }, 550); };
    r.onpointerup = r.onpointerleave = () => { if (lp && lp !== 'fired') clearTimeout(lp); lp = null; };
  });
  $$('[data-more]', m).forEach(b => b.onclick = ev => { ev.stopPropagation(); openPairMenu(b, +b.dataset.more); });
  $$('[data-pq]', m).forEach(b => b.onclick = async () => { $$('.lac-c.on', m).forEach(x => x.classList.remove('on')); b.classList.add('on'); await playWord(b.dataset.pq); await new Promise(r => setTimeout(r, 350)); await playWord(b.dataset.pa); b.classList.remove('on'); });
  if (view === 'home') {
    $$('[data-snd]', m).forEach(b => b.onclick = () => selectSound(b.dataset.snd));
    $$('[data-tile]', m).forEach(b => b.onclick = () => selectTile(b.dataset.tile));
  }
  if (view === 'summary') {
    const am = $('#againMiss'); if (am) am.onclick = drillMisses;
    $('#again').onclick = () => D.restart ? D.restart() : startDrill(D.ex.i, D.mode, { idvar: D.idvar });
    $('#tomode').onclick = () => go('detail', { ex: (D.label ? D.items[0].ex : D.ex).i });
    $('#nextex').onclick = nextExercise;
    $$('[data-back-ex]', m).forEach(b => b.onclick = () => D.label ? go('progress') : go('detail', { ex: D.ex.i }));
  }
  if (view === 'progress') {
    $$('[data-ptab]', m).forEach(b => b.onclick = () => go('progress', { ptab: b.dataset.ptab, keepScroll: true }));
    $$('#wfilt button', m).forEach(b => b.onclick = () => go('progress', { wfilter: b.dataset.v, keepScroll: true }));
    const dw = $('#drillweak'); if (dw) dw.onclick = drillWeak;
    $$('[data-dsel2]', m).forEach(b => b.onclick = () => { setDialectChoice(b.dataset.dsel2); go('progress', { keepScroll: true }); });
    $$('[data-rsel]', m).forEach(b => b.onclick = () => go('progress', { rsel: b.dataset.rsel, ropen: null, keepScroll: true }));
    $$('[data-ropen]', m).forEach(b => b.onclick = () => go('progress', { ropen: S.ropen === b.dataset.ropen ? '-' : b.dataset.ropen, keepScroll: true }));
    /* a weak pair's own drill: a round on exactly that pair */
    $$('[data-weak]', m).forEach(b => b.onclick = () => { const w = WEAK[+b.dataset.weak]; if (w) startDrill(w.e.i, 'identify', { pairs: [[w.a, w.b]], label: `${w.a} / ${w.b}`, exFor: () => w.e, exIds: [w.e.id] }); });
  }
  if (view === 'settings') {
    $$('[data-dial]', m).forEach(b => b.onclick = () => { S.dialect = b.dataset.dial; recalc(); $$('[data-dial]', m).forEach(x => x.setAttribute('aria-checked', x === b)); saveSetting({ dialect: S.dialect }, 'dial'); updateVoice(); playWord('ski'); });
    $$('[data-sw]', m).forEach(b => b.onclick = () => { const k = b.dataset.sw; S[k] = !S[k]; $('.switch', b).setAttribute('aria-checked', S[k]); saveSetting({ [k]: S[k] }, k); if (k === 'mixed') { $('#dgrid').classList.toggle('off', S.mixed); recalc(); } updateVoice(); });
    $$('#lenSeg button', m).forEach(b => b.onclick = () => { S.len = +b.dataset.v; $$('#lenSeg button', m).forEach(x => x.setAttribute('aria-checked', x === b)); saveSetting({ len: S.len }, 'len'); });
    $$('#themeSeg button', m).forEach(b => b.onclick = () => { S.theme = b.dataset.v; $$('#themeSeg button', m).forEach(x => x.setAttribute('aria-checked', x === b)); applyTheme(); saveSetting({ theme: S.theme }, 'theme'); });
  }
}
/* Misses again: a round of exactly the missed items (spec "Round summary"). */
function drillMisses() {
  const missed = D.items.filter((it, k) => D.res[k] && !D.res[k].ok), ex = D.ex, mode = D.mode, label = (D.label || drillTitle()) + ' · misses';
  if (!missed.length) return;
  const items = missed.map(it => Object.assign({}, it));
  if (mode === 'focus') return startFocus(ex, { items, label });
  if (mode === 'focusq') return startFocusQ(ex, { items, label });
  startDrill(ex.i, mode, { items, pairs: items.map(it => it.pair), label, exIds: [...new Set(items.map(it => (it.ex || ex).id))] });
}
async function drillWeak() {
  await ensureTakes(WEAK.map(w => w.e.id));
  const ws = WEAK.filter(w => hasAudio(w.a) && hasAudio(w.b));
  if (!ws.length) return;
  startDrill(ws[0].e.i, 'identify', { pairs: ws.map(w => [w.a, w.b]), n: ws.length * 3, label: 'Weak pairs', exFor: p => ws.find(w => w.a === p[0]).e, exIds: ws.map(w => w.e.id) });
}

/* =======================================================================
   STORING ANSWERS (api/v1/answers) — one row per answered item, as it is
   answered; a skipped item (audio failure) is never sent.
   ======================================================================= */
function setDbDown(down) {
  if (S.dbDown === down) return;
  S.dbDown = down;
  if (down) toast(`${I.warn.replace(' width="22" height="22"', ' width="15" height="15" style="vertical-align:-3px"')} &nbsp;Results are not being saved`);
  const st = $('#drill .pips');
  if (st && down && !$('#drill .banner')) st.insertAdjacentHTML('afterend', `<div class="banner" title="The database is not reachable">${I.warn.replace(' width="22" height="22"', '')} Results are not being saved</div>`);
  if (!down) $$('#drill .banner').forEach(b => b.remove());
}
function saveAnswer(k) {
  const it = D.items[k], r = D.res[k], m = D.mode, ex = it.ex || D.ex;
  const pt = m === 'axb' ? it.X : m === 'focus' ? it.tq : it.take;
  const body = { round: D.round, label: D.label || null, len: D.items.length, item: k, ex: ex.id, mode: m,
    target: m === 'focus' ? it.q : it.target, pair: it.pair && it.pair.length === 2 ? it.pair : null,
    played: pt ? { word: m === 'focus' ? it.q : m === 'focusq' ? aKey(it.a) : it.target, d: pt.d, sex: pt.sex, f: pt.f } : null,
    choice: m === 'record' ? null : (r.chosen === undefined ? null : String(r.chosen)), ok: !!r.ok,
    grade: m === 'record' ? r.grade : null, ref_d: m === 'axb' && it.refD ? it.refD : null, setting: S.mixed ? 'mixed' : S.dialect };
  fetch('api/v1/answers', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    .then(async res => { if (res.ok) return setDbDown(false); console.warn('Øre: answer not saved', res.status); if (await isDbDown(res)) setDbDown(true); },
          e => { console.warn('Øre: answer not saved', e); setDbDown(true); });
}
async function refreshProgress() {
  let r;
  try { r = await fetch('api/v1/progress', { credentials: 'same-origin' }); }
  catch (e) { PROG = null; setDbDown(true); applyProgress(); return; }
  if (r.ok) { try { PROG = await r.json(); setDbDown(false); } catch (e) { PROG = null; } }
  else { PROG = null; if (await isDbDown(r)) setDbDown(true); }
  applyProgress();
}

/* keyboard */
document.addEventListener('keydown', ev => {
  const tag = (ev.target.tagName || '').toLowerCase(), typing = tag === 'input' || tag === 'textarea' || tag === 'select';
  if ((ev.key === 'k' && (ev.metaKey || ev.ctrlKey)) || (ev.key === '/' && !typing && S.view !== 'drill')) { ev.preventDefault(); openCmdk(); return; }
  if (ev.key === 'Escape' && $('.pmenu')) { closeMenu(); return; }
  if ($('.cmdk')) return;
  if (S.view === 'home') { if (ev.key === 'Escape' && S.sheetOpen) { ev.preventDefault(); setDrawer(false); } return; }
  if (S.view === 'detail' && ev.key === 'Escape' && S.sheetOpen) { ev.preventDefault(); setDrawer(false); return; }
  if (S.view === 'detail' && !typing && /^[1-5]$/.test(ev.key)) { const b = $$('.mode')[+ev.key - 1]; if (b) b.click(); return; }
  if (S.view === 'summary' && !typing) { if (ev.key === 'Enter') { ev.preventDefault(); $('#again').click(); } if (ev.key.toLowerCase() === 'm' && $('#againMiss')) $('#againMiss').click(); return; }
  if (S.view === 'progress' && !typing && ev.key === 'Enter' && $('#drillweak')) { ev.preventDefault(); drillWeak(); return; }
  if (S.view !== 'drill' || !D) return;
  if (ev.key === 'Escape') { ev.preventDefault(); $('#dx').click(); return; }
  if ($('#skip') && ev.key === 'Enter') { ev.preventDefault(); $('#skip').click(); return; }
  if (D.mode === 'write' && typing && ev.key === 'Enter' && D.answered) { ev.preventDefault(); nextItem(); return; }
  if (D.mode === 'write' && typing) { if (ev.key === ' ' && !ev.target.value) { ev.preventDefault(); replay(); } return; }
  if (ev.key === ' ') { ev.preventDefault(); if (D.mode === 'record') $('#bp').click(); else replay(); }
  else if (ev.key === 'Enter') { ev.preventDefault(); nextItem(); }
  else if (/^[1-9]$/.test(ev.key) && D.mode !== 'record') { const b = $$('.opt')[+ev.key - 1]; if (b) answer(b.dataset.ans); }
  else if (/^[1-3]$/.test(ev.key) && D.mode === 'record') grade(+ev.key - 1);
  else if (D.mode === 'axb' && /^[axb]$/i.test(ev.key)) playAXB(ev.key.toUpperCase());
  else if (D.mode === 'record' && ev.key.toLowerCase() === 'r') toggleRec();
  else if (D.mode === 'record' && ev.key.toLowerCase() === 'p' && !$('#both').disabled) playBoth();
});
$$('[data-nav]').forEach(b => b.onclick = () => go(b.dataset.nav));
$('#voice').onclick = ev => { ev.stopPropagation(); if ($('.dmenu')) closeMenu(); else openDialectMenu(); };
$('#kbar').onclick = () => openCmdk();

/* ---------- responsive frame ----------
   The mockup's Desktop / Phone toggle is gone: the app is `phone` when the
   viewport is 640px or narrower (the mockup's own container breakpoint),
   `desk` otherwise, and follows resizes and rotation. */
const PHONE_MQ = matchMedia('(max-width: 640px)');
function setDev(v) { S.dev = v; $('#device').className = 'device ' + v + (S.view === 'drill' ? ' focus' : '') + (S.sheetOpen && S.view === 'home' ? ' dopen' : ''); }
function syncDev() { const v = PHONE_MQ.matches ? 'phone' : 'desk'; if (v !== S.dev) setDev(v); }
(PHONE_MQ.addEventListener ? PHONE_MQ.addEventListener('change', syncDev) : PHONE_MQ.addListener(syncDev));

/* ---------- boot ----------
   The skeleton (the mockup's Loading state) shows until the catalogue has
   been built by ore-backend; settings and results load beside it. */
async function loadCatalogue() {
  for (let attempt = 0; ; attempt++) {
    try {
      const r = await fetch('api/v1/catalogue', { credentials: 'same-origin' });
      if (r.ok) return await r.json();
      if (r.status !== 503) throw new Error(`HTTP ${r.status}`);
    } catch (e) { if (attempt > 2) toast(`Catalogue · ${esc(e.message || 'unreachable')}`); }
    await new Promise(res => setTimeout(res, Math.min(4000, 800 + attempt * 400)));
  }
}
/* true = loaded; false = the database is down; null = some other failure */
async function loadSettings() {
  const fallback = () => { try { const t = localStorage.getItem('ore.theme'); if (t) S.theme = t; } catch (e2) {} };
  let r;
  try { r = await fetch('api/v1/settings', { credentials: 'same-origin' }); }
  catch (e) { fallback(); return false; }
  if (!r.ok) { fallback(); return (await isDbDown(r)) ? false : null; }
  try {
    const v = await r.json();
    Object.assign(S, { dialect: v.dialect, mixed: v.mixed, autoplay: v.autoplay, len: v.len, theme: v.theme });
    applyTheme(); return true;
  } catch (e) { fallback(); return null; }
}
async function boot() {
  syncDev();
  go('loading');
  const [cat, settingsOk] = await Promise.all([loadCatalogue(), loadSettings(), refreshProgress(), loadCells()]);
  IDX = cat.exercises; LAC = cat.lac;
  deriveData();
  if (settingsOk === false) setDbDown(true);
  updateVoice();
  go('home');
  /* the Settings dialect cards play a sample of "ski" (as in the mockup) */
  const sample = byTitle('i: - y:'); if (sample) ensureTakes([sample.id]);
}
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js', { scope: './' }).catch(e => console.warn('Øre: service worker', e));
boot();
