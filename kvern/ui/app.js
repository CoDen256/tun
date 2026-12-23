/* kvern — the approved mockup, on real data.

   THIS FILE IS THE MOCKUP'S OWN SCRIPT
   (openspec/changes/kvern/mockups/kvern-mockup.html) with ONE thing changed:
   where it had an invented catalogue in memory, it has the API. Every
   renderer, class name, string, key handler and transition below is the
   mockup's. Where something had to move, the comment says which requirement
   moved it.

   WHAT THE SERVER DOES AND WHAT THIS DOES. The server finds and ranks (it
   has the index); this marks (it has the page). `/api/search` hands back the
   PARSED, RESOLVED query — the same structure the ranking used — and
   `matchLine` below is the mockup's own matcher running over it. So a hit
   and its yellow can never disagree about which form matched, which is the
   one thing splitting the two halves could have broken.

   ADDRESSES ARE REAL, not hashes (design.md, "Where the mockup stands in"):
   every search with its filters, every show and every page is a URL, and
   Back works. They are query parameters on `/` rather than path segments so
   that every asset URL on the page stays relative and the page is identical
   at `/kvern/` behind the gateway and at `/` on the standalone port. */

const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* ---- the API ---------------------------------------------------------- */
/* One place that talks to the server, so "the database is down" and "nothing
   is indexed yet" are two states the whole page shares instead of eight
   call sites each inventing an answer (spec "Problems are said in one
   line"). */
let DOWN = null;                                     // the one-line reason, or null
const api = async (path, opts) => {
  const r = await fetch(path, { credentials: 'same-origin', ...opts });
  if (r.status === 503) {
    const body = await r.json().catch(() => ({}));
    DOWN = body.detail || 'This is unavailable just now.';
    throw Object.assign(new Error(DOWN), { down: true });
  }
  if (!r.ok) throw Object.assign(new Error(`${r.status} ${path}`), { status: r.status });
  DOWN = null;
  return r.status === 204 ? null : r.json();
};
const send = (path, method, body) => api(path, {
  method, headers: { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
});

/* ---- icons and small formatters, verbatim from the mockup ------------- */
const I = (d, x = '') => `<svg class="i" viewBox="0 0 24 24" aria-hidden="true" ${x}>${d}</svg>`;
const IC = {
  dn: I('<path d="M6 9.500l6 6 6-6"/>'), x: I('<path d="M7 7l10 10M17 7L7 17"/>'),
  ck: I('<path d="M5 12.500l4.500 4.500L19 7.500"/>'),
  dots: I('<path d="M5.500 12h.01M12 12h.01M18.500 12h.01" stroke-width="2.600"/>'),
  grip: I('<path d="M9 7h.01M15 7h.01M9 12h.01M15 12h.01M9 17h.01M15 17h.01" stroke-width="2.600"/>'),
  lf: I('<path d="M14.500 6l-6 6 6 6"/>'), find: I('<circle cx="11" cy="11" r="6"/><path d="M15.500 15.500L20 20"/>'),
  off: I('<circle cx="12" cy="12" r="8"/><path d="M6.500 6.500l11 11"/>'),
  out: I('<path d="M13 5h6v6M19 5l-9 9M11 6H6v12h12v-5"/>'),
  copy: I('<rect x="9" y="9" width="10" height="10" rx="2"/><path d="M15 9V5H5v10h4"/>'),
  sort: I('<path d="M5 7h14M7.500 12h9M10 17h4"/>'),
};
const PLAY = '<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 1l9 5-9 5z"/></svg>';
const nf = n => Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
const clock = ms => { const s = ms / 1000 | 0, h = s / 3600 | 0, m = (s % 3600) / 60 | 0; return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s % 60).padStart(2, '0'); };
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;

/* An episode's labels. The mockup invented its dates from the episode
   number; these come from NRK, formatted once on the server (api/common.py)
   so there is not a second list of month names here. */
const dated = e => !!(e && e.dated);
const epd = e => e.date || '';
const epn = e => dated(e) ? `${epd(e)} ${e.y}` : `S${e.sn} E${e.en}`;
const epl = e => dated(e) ? `${epd(e)} ${e.y}` : `${epn(e)}, ${e.y}`;

/* The still. The mockup drew one per show; kvern shows NRK's own picture
   from NRK's image host and keeps only the URL (design.md). A show without
   one gets a plain tile, never a broken image. */
const art = s => s && s.art
  ? `<img class="art" src="${esc(s.art)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.className='art none';this.removeAttribute('src')">`
  : '<span class="art none" aria-hidden="true"></span>';

/* ---- state ------------------------------------------------------------ */
const F0 = () => ({ cat: [], show: [], lang: 'all', tr: false, exp: false, y: null });
const SORTS = { best: 'Best match', newest: 'Newest', oldest: 'Oldest', shuffle: 'Shuffle' };
const ST = { sub: ['Subtitled', 'var(--acc)'], none: ['No subtitles', 'var(--none)'], geo: ['Norway only', 'var(--geo)'],
             exp: ['Expired', 'var(--bad)'], soon: ['Upcoming', 'var(--ink)'], ign: ['Ignored', 'var(--line2)'],
             /* the two the mockup never had to draw — see app.css's note */
             fail: ['Could not be read', 'var(--bad)'], wait: ['Not fetched yet', 'var(--wait)'] };

const S = {
  v: 'search', q: '', off: new Set(), f: F0(), sort: 'best', group: true, sel: 0, open: new Set(), max: 40,
  lead: 3, cats: { search: [], crawl: [] }, lib: { q: '', st: 'all', cat: '' }, show: null, from: null, libY: 0,
  dim: '', night: true, time: '03:00', rps: 1, reread: true, recheck: true, ignored: [], archive: {},
  saved: [], rec: [], span: [1998, new Date().getFullYear()], ready: false,
};

let H = [];           // the rows the server ranked (one per show when grouped)
let V = [];           // the rows on screen, in order, including unfolded ones
let Q = { groups: [], forms: {}, show_match: null };
/* THE NUMBERS ARRIVE AFTER THE ROWS. On a full corpus the total, the number
   of shows, the year chart and each show's "N more" cost an order of
   magnitude more than the forty lines themselves — measured on 30 million:
   92 ms for the rows, 304 ms for the counts. design.md's own risk note says
   what to do about it ("results are shown first and counts follow"), so
   these start unknown and are filled in by `loadCounts`. `null` is a real
   state the renderers handle, not a zero. */
let TOTAL = null, SHOWS = null, MORE = false, YEARS = [], REFS = { shows: {}, eps: {} };
const FOLD = new Map();   // showId -> the further lines, once fetched
const EPS = new Map();    // programmeId -> { ...ep, lines }

/* ---- the matcher: the mockup's own, over the server's parsed query ----- */
const TOK = /[\p{L}\d]+/gu;
const toks = s => [...String(s).matchAll(TOK)].map(m => ({ w: m[0].toLowerCase(), i: m.index, n: m[0].length }));
const hydrate = groups => groups.map(g => ({
  must: g.must.map(p => ({ ex: p.ex, w: p.w.map(t => ({ ...t, re: t.re ? new RegExp(t.re, 'u') : null })) })),
  not: g.not.map(p => ({ ex: p.ex, w: p.w.map(t => ({ ...t, re: t.re ? new RegExp(t.re, 'u') : null })) })),
}));
const hitTok = (t, w) => w.re ? (w.re.test(t) ? 2 : 0) : t === w.w ? 2 : (w.fs && w.fs.includes(t)) ? 1 : 0;
function seq(k, ws) {
  let best = null;
  for (let i = 0; i + ws.length <= k.length; i++) {
    let mn = 2; const at = [];
    for (let j = 0; j < ws.length; j++) { const h = hitTok(k[i + j].w, ws[j]); if (!h) { mn = 0; break } mn = Math.min(mn, h); at.push([i + j, h]) }
    if (mn && (!best || mn > best.mn)) best = { mn, at };
  }
  if (ws.length === 1 && best) { const at = []; k.forEach((t, i) => { const h = hitTok(t.w, ws[0]); if (h) at.push([i, h]) }); best.at = at }
  return best;
}
function matchLine(k, g) {
  for (const n of g.not) if (seq(k, n.w)) return null;
  let tier = 1; const at = [];
  for (const m of g.must) {
    let r = seq(k, m.w);
    if (r) { tier = Math.max(tier, r.mn === 2 ? 1 : 2) }
    else if (!m.ex && m.w.length > 1) {
      const a = [];
      for (const w of m.w) { const i = k.findIndex((t, x) => hitTok(t.w, w) && !a.some(y => y[0] === x)); if (i < 0) return null; a.push([i, hitTok(k[i].w, w)]) }
      r = { at: a }; tier = 3;
    } else return null;
    at.push(...r.at);
  }
  return { tier, at };
}
const bestMatch = k => { let b = null; for (const g of Q.groups) { const m = matchLine(k, g); if (m && (!b || m.tier < b.tier)) b = m } return b };
const mk = x => { const b = bestMatch(x.k || (x.k = toks(x.t))); return b ? b.at : null };
function paint(l, at, words) {
  let o = '', p = 0, open = 0; const m = new Map(at || []); const k = l.k || (l.k = toks(l.t));
  k.forEach((t, i) => {
    const h = m.get(i) || 0, gap = esc(l.t.slice(p, t.i)), w = esc(l.t.substr(t.i, t.n));
    if (open && h !== open) { o += '</mark>'; open = 0 }
    o += gap;
    if (h && !open) { o += `<mark${h === 1 ? ' class="f"' : ''}>`; open = h }
    o += words ? `<span class="w" data-a="word">${w}</span>` : w;
    p = t.i + t.n;
  });
  return o + (open ? '</mark>' : '') + esc(l.t.slice(p));
}

/* ---- addresses -------------------------------------------------------- */
const params = () => {
  const p = new URLSearchParams();
  if (S.v !== 'search') p.set('v', S.v);
  if (S.v === 'show') p.set('id', S.show);
  if (S.v === 'search' || S.v === 'show') {
    if (S.q.trim()) p.set('q', S.q.trim());
    if (S.off.size) p.set('off', [...S.off].join(','));
    S.f.cat.forEach(c => p.append('cat', c));
    S.f.show.forEach(x => p.append('show', x));
    if (S.f.y) { p.set('y0', S.f.y[0]); p.set('y1', S.f.y[1]) }
    if (S.f.lang !== 'all') p.set('lang', S.f.lang);
    if (S.f.tr) p.set('tr', '1');
    if (S.f.exp) p.set('exp', '1');
    if (S.sort !== 'best') p.set('sort', S.sort);
  }
  if (S.v === 'library') {
    if (S.lib.q) p.set('lq', S.lib.q);
    if (S.lib.cat) p.set('lcat', S.lib.cat);
    if (S.lib.st !== 'all') p.set('lst', S.lib.st);
  }
  const s = p.toString();
  return location.pathname + (s ? '?' + s : '');
};
const pushState = replace => {
  const url = params();
  if (url === location.pathname + location.search) return;
  history[replace ? 'replaceState' : 'pushState'](null, '', url);
};
function readState() {
  const p = new URLSearchParams(location.search);
  const v = p.get('v') || 'search';
  S.v = PAGES.includes(v) ? v : 'search';
  S.show = p.get('id') || S.show;
  S.q = p.get('q') || '';
  S.off = new Set((p.get('off') || '').split(',').filter(Boolean));
  S.f = F0();
  S.f.cat = p.getAll('cat'); S.f.show = p.getAll('show');
  if (p.get('y0') && p.get('y1')) S.f.y = [+p.get('y0'), +p.get('y1')];
  S.f.lang = ['nb', 'nn'].includes(p.get('lang')) ? p.get('lang') : 'all';
  S.f.tr = p.get('tr') === '1'; S.f.exp = p.get('exp') === '1';
  S.sort = SORTS[p.get('sort')] ? p.get('sort') : S.sort;
  S.lib = { q: p.get('lq') || '', cat: p.get('lcat') || '', st: p.get('lst') || 'all' };
}
const searchQuery = (over = {}) => {
  const f = over.f || S.f, p = new URLSearchParams();
  p.set('q', over.q !== undefined ? over.q : S.q);
  if (S.off.size && !over.noOff) p.set('off', [...S.off].join(','));
  f.cat.forEach(c => p.append('cat', c));
  (over.show !== undefined ? over.show : f.show).forEach(x => p.append('show', x));
  if (f.y) { p.set('y0', f.y[0]); p.set('y1', f.y[1]) }
  if (f.lang !== 'all') p.set('lang', f.lang);
  if (f.tr) p.set('tr', '1');
  if (f.exp) p.set('exp', '1');
  p.set('sort', over.sort || S.sort);
  p.set('group', (over.group !== undefined ? over.group : S.group) ? '1' : '0');
  p.set('limit', over.limit || S.max);
  return p.toString();
};

/* ---- search page ------------------------------------------------------ */
let seqNo = 0, timer = null;

/* Debounced, and sequenced. "Results appear while typing" (spec) with one
   request in flight: a late answer to an older query is dropped rather than
   drawn over a newer one, which is the only way a fast typist can end up
   looking at the wrong results. */
const search = (keep, now) => {
  clearTimeout(timer);
  const go = () => doSearch(keep);
  if (now) return go();
  timer = setTimeout(go, 80);
};

async function doSearch(keep) {
  const has = S.q.trim() !== '';
  $('#start').hidden = has; $('#found').hidden = !has; $('#qx').hidden = !has; $('#qs').hidden = !has;
  if (!has) {
    Q = { groups: [], forms: {}, show_match: null };
    drawForms(); drawStart(); starState();
    return;
  }
  if (!keep) { S.sel = 0; S.max = 40 }
  const mine = ++seqNo;
  let body;
  try { body = await api('api/search?' + searchQuery()) }
  catch (err) { if (mine === seqNo) drawUnavailable(err); return }
  if (mine !== seqNo) return;
  Q = { groups: hydrate(body.query.groups), forms: body.query.forms, show_match: body.query.show_match };
  REFS = body.refs || { shows: {}, eps: {} };
  TOTAL = body.total; SHOWS = body.shows; MORE = body.more; YEARS = body.years || [];
  S.ready = body.ready;
  H = body.rows.map(row => ({
    ...row, l: { t: row.t, ms: row.ms }, e: REFS.eps[row.prog], s: REFS.shows[row.show],
    i: row.i, n: row.count,
  }));
  H.forEach(h => { h.at = mk(h.l) });
  EMPTY = body.empty || [];
  FOLD.clear();
  drawForms(); drawYears(); drawTools(); drawHits(); drawPane(); starState();
  if (!body.counted) loadCounts(mine);
}

async function loadCounts(mine) {
  let body;
  try { body = await api('api/search/counts?' + searchQuery()) }
  catch (err) { if (err.down) return; throw err }
  if (mine !== seqNo) return;
  TOTAL = body.total; SHOWS = body.shows; YEARS = body.years;
  EMPTY = body.empty || [];
  H.forEach(h => { if (h.n == null) h.n = body.per_show[h.show] });
  const keep = V[S.sel];
  drawYears(); drawTools(); drawHits();
  S.sel = Math.max(0, V.indexOf(keep));
  const el = $('#h' + S.sel);
  if (el) el.setAttribute('aria-selected', 'true');
}

let EMPTY = [];

function drawUnavailable(err) {
  if (!err.down) throw err;
  $('#res').innerHTML = `<p class="note">${esc(DOWN)}</p>`;
  $('#yrs').innerHTML = ''; $('#tools').innerHTML = ''; $('#pane').innerHTML = '';
}

/* Two filter objects are the same search, whatever order their keys happen
   to be in. `JSON.stringify` is key-order sensitive, and the server builds
   its copy in a different order from `F0()` — so comparing the raw JSON made
   the star never read as pressed, and a second click saved a duplicate
   instead of removing the one that was already there. Canonicalised here,
   once, for the star, the saved list and the address alike. */
const fkey = f => JSON.stringify([
  [...(f.cat || [])].sort(), [...(f.show || [])].sort(),
  f.y ? [f.y[0], f.y[1]] : null, f.lang || 'all', !!f.tr, !!f.exp,
]);
const same = x => x.q === S.q.trim() && x.sort === S.sort
  && fkey(x.f) === fkey(S.f)
  && JSON.stringify([...(x.off || [])].sort()) === JSON.stringify([...S.off].sort());
function starState() {
  const on = S.saved.some(same);
  $('#qs').setAttribute('aria-pressed', on);
  $('#qs').setAttribute('aria-label', on ? 'Remove from saved' : 'Save this search');
}

function drawForms() {
  const sh = Q.show_match;
  const chips = Object.entries(Q.forms).map(([word, fs]) =>
    `<div class="fg">${fs.map((x, i) => `<button ${i ? `data-a="form" data-w="${esc(x)}" aria-pressed="${!S.off.has(x)}"` : 'tabindex="-1" style="cursor:default"'}>${esc(x)}</button>`).join('')}</div>`);
  /* A form the operator dropped is not in the server's list any more (it
     filtered it out of the query), so it is added back here, unpressed —
     otherwise switching one off would make its own button disappear and
     there would be no way to switch it on again. */
  const dropped = [...S.off].filter(w => !Object.values(Q.forms).flat().includes(w));
  if (dropped.length) chips.push(`<div class="fg">${dropped.map(w => `<button data-a="form" data-w="${esc(w)}" aria-pressed="false">${esc(w)}</button>`).join('')}</div>`);
  $('#forms').innerHTML = (sh ? `<button class="toshow" data-a="show" data-id="${esc(sh.id)}">Open ${esc(sh.t)}</button>` : '') + chips.join('');
}

function drawYears() {
  const [Y0, Y1] = S.span, n = {};
  YEARS.forEach(y => n[y.y] = y.n);
  const mx = Math.max(1, ...Object.values(n)), y = S.f.y, el = $('#yrs');
  const span = Y1 - Y0 + 1;
  if (el.dataset.span !== String(span)) {
    el.dataset.span = String(span);
    const ticks = [];
    for (let v = Math.ceil(Y0 / 5) * 5; v <= Y1; v += 5) ticks.push(v);
    el.innerHTML = '<div class="bars">' + Array.from({ length: span }, () => '<div class="b"><i></i><em></em></div>').join('') + '</div>'
      + '<div class="ax">' + ticks.map(v => `<span style="left:${(v - Y0 + .5) / span * 100}%">${v}</span>`).join('') + '</div>';
  }
  el.querySelectorAll('.b').forEach((b, i) => {
    const v = Y0 + i, c = n[v] || 0;
    b.className = 'b' + (c ? '' : ' z') + (y && (v < y[0] || v > y[1]) ? ' out' : '');
    b.firstChild.style.height = c ? Math.max(8, c / mx * 100) + '%' : '2px';
    b.lastChild.textContent = `${v}, ${c || 'none'}`;
  });
}

const chip = (a, t, on, x) => `<button class="chip${on ? ' on' : ''}" data-a="${a}" aria-haspopup="true"><span>${t}</span>${on && x ? `<span data-a="unf" data-k="${x}" role="button" aria-label="Remove" style="display:grid;margin-right:-5px">${IC.x}</span>` : IC.dn}</button>`;
const showTitle = id => (REFS.shows[id] && REFS.shows[id].t) || FACETNAMES[id] || id;
const catName = id => (S.cats.search.find(c => c.c === id) || {}).t || id;
let FACETNAMES = {};
function drawTools() {
  const f = S.f;
  $('#tools').innerHTML =
    chip('fcat', f.cat.length ? esc(f.cat.length > 2 ? f.cat.length + ' categories' : f.cat.map(catName).join(', ')) : 'Category', f.cat.length, 'cat')
    + chip('fshow', f.show.length ? esc(f.show.length > 1 ? f.show.length + ' shows' : showTitle(f.show[0])) : 'Show', f.show.length, 'show')
    + (f.y ? chip('noop', f.y[0] === f.y[1] ? f.y[0] : f.y.join('–'), 1, 'y') : '')
    + chip('flang', f.lang === 'nb' ? 'Bokmål' : f.lang === 'nn' ? 'Nynorsk' : 'Language', f.lang !== 'all' || f.tr, 'lang')
    + (f.exp ? chip('noop', 'With expired', 1, 'exp') : '')
    + `<span class="sp"></span><span class="cnt num">${TOTAL === null ? ''
        : `<b>${nf(TOTAL)}</b> ${TOTAL === 1 ? 'line' : 'lines'}${SHOWS > 1 ? ` in ${SHOWS} shows` : ''}`}</span>`
    + `<button class="plain" data-a="fsort" aria-haspopup="true">${IC.sort}${SORTS[S.sort]}</button>`;
}

const row = (h, n, ex = '') => `<div class="hit" role="option" tabindex="-1" id="h${n}" data-a="pick" data-n="${n}" aria-selected="${n === S.sel}">${ex === 'in' ? `<span class="epi num">${dated(h.e) ? epd(h.e) : epn(h.e)}<br>${h.e.y}</span>` : `<span class="th">${art(h.s)}</span>`}<div><p class="say">${paint(h.l, h.at)}</p><div class="meta">${ex === 'in' ? '' : `<b>${esc(h.s ? h.s.t : h.show)}</b><span class="num">${esc(epl(h.e))}</span>`}${h.nn ? '<span class="tag">Nynorsk</span>' : ''}${h.tr ? '<span class="tag">Translated</span>' : ''}${h.exp ? '<span class="tag">Expired</span>' : ''}${ex && ex !== 'in' ? ex : ''}</div></div><div class="act"><button class="go" data-a="play" data-e="${esc(h.prog)}" data-i="${h.i}" ${h.exp ? 'disabled' : ''} aria-label="Open at NRK, ${clock(h.l.ms)}">${PLAY}${clock(h.l.ms)}</button><button class="ic" data-a="rowm" data-n="${n}" aria-label="More" aria-haspopup="true">${IC.dots}</button></div></div>`;

function drawHits() {
  V = []; let html = '';
  if (!H.length) { $('#res').innerHTML = nil(); return }
  if (S.group && S.f.show.length !== 1) {
    for (const h of H) {
      const id = h.show, open = S.open.has(id), more = h.n == null ? 0 : h.n - 1;
      const n = V.push(h) - 1;
      html += row(h, n, more > 0 ? `<button class="more6" data-a="fold" data-id="${esc(id)}" aria-expanded="${open}">${open ? 'Show less' : more + ' more'}</button>` : '');
      if (more > 0) {
        const kids = open ? (FOLD.get(id) || []) : [];
        html += `<div class="fold${open ? ' open' : ''}" id="fold-${esc(id)}"><div>${kids.map(k => row(k, V.push(k) - 1, 'in')).join('')}</div></div>`;
      }
    }
  } else {
    H.forEach(h => html += row(h, V.push(h) - 1));
    if (MORE) html += '<button class="morebtn" data-a="more">Show more</button>';
  }
  $('#res').innerHTML = html;
}

function nil() {
  if (!S.ready) return '<div class="nil"><h2>Nothing to search yet.</h2><button data-a="go" data-v="crawler">Open the Crawler</button></div>';
  const f = S.f;
  return `<div class="nil"><h2>Nobody said that${f.y || f.cat.length || f.show.length ? ' here' : ''}.</h2>${EMPTY.map(({ label, key, n }) => `<button data-a="relax" data-k="${esc(key)}">${esc(label)}<span class="num">${n} ${n > 1 ? 'lines' : 'line'}</span></button>`).join('')}</div>`;
}

/* ---- the still with its subtitle, and the transcript ------------------ */
let P = null;
async function episode(id) {
  if (EPS.has(id)) return EPS.get(id);
  const body = await api(`api/episode/${encodeURIComponent(id)}`);
  const ep = { ...body.ep, show: body.show, lines: body.lines.map(l => ({ ms: l.ms, t: l.t })) };
  EPS.set(id, ep);
  return ep;
}
function paneHTML(e, i) {
  const s = e.show, l = e.lines[i], dur = (e.m || 1) * 6e4;
  return `<div class="still">${art(s)}<button class="open" data-a="play" data-e="${esc(e.id)}" data-i="${i}" ${e.st === 'exp' ? 'disabled' : ''}>${e.st === 'exp' ? 'Expired at NRK' : PLAY + 'Open at ' + clock(l.ms)}</button><p class="sub"><span>${paint(l, mk(l))}</span></p></div>
 <div class="ph"><div class="t"><h2><button data-a="show" data-id="${esc(s.id)}">${esc(s.t)}</button></h2><p class="num">${esc(epl(e))}, ${e.m} min</p></div><button class="ic" data-a="panem" aria-label="More" aria-haspopup="true">${IC.dots}</button></div>
 <div class="rail" data-a="rail">${e.lines.map(x => mk(x) ? `<i style="left:${x.ms / dur * 100}%"></i>` : '').join('')}<b style="left:${l.ms / dur * 100}%"></b></div>
 <div class="script" tabindex="0" aria-label="Transcript">${e.lines.map((x, j) => `<div class="ln${j === i ? ' cur' : ''}${j && x.ms - e.lines[j - 1].ms > 12e3 ? ' gap' : ''}" data-j="${j}"><button class="tm" data-a="line" data-j="${j}" aria-label="Show ${clock(x.ms)}">${clock(x.ms)}</button><p>${paint(x, mk(x), 1)}</p></div>`).join('')}</div>`;
}
function fillPane(box, e, i) {
  const fresh = !P || P.e.id !== e.id || !box.querySelector('.script');
  P = { e, i };
  const keep = !fresh && box.querySelector('.script').scrollTop, x = box.querySelector('.cl');
  box.innerHTML = (x ? x.outerHTML : '') + paneHTML(e, i);
  const sc = box.querySelector('.script'), c = sc.querySelector('.cur'), to = c.offsetTop - sc.offsetTop - sc.clientHeight * .32;
  if (fresh || calm) sc.scrollTop = to; else { sc.scrollTop = keep; sc.scrollTo({ top: to, behavior: 'smooth' }) }
}
const wide = () => innerWidth > 1020;
async function drawPane() {
  const h = V[S.sel], p = $('#pane');
  if (!h) { p.innerHTML = ''; P = null; return }
  if (!wide()) {
    /* Narrowing past the breakpoint hides the pane in CSS but would leave
       its markup — and `P`, which the transcript's own handlers read —
       pointing at whatever was last selected on a wide screen. Cleared here,
       unless the sheet is open, which IS the narrow screen's pane and owns
       `P` while it is up. */
    if (!$('#drawer').innerHTML) { p.innerHTML = ''; P = null }
    return;
  }
  try { fillPane(p, await episode(h.prog), h.i) }
  catch (err) { if (err.down) p.innerHTML = `<p class="note">${esc(DOWN)}</p>`; else throw err }
}
function select(n, by) {
  n = Math.max(0, Math.min(V.length - 1, n));
  const o = $('#h' + S.sel); o && o.setAttribute('aria-selected', 'false');
  S.sel = n;
  const el = $('#h' + n); if (!el) return;
  el.setAttribute('aria-selected', 'true');
  if (by === 'key') el.scrollIntoView({ block: 'nearest', behavior: calm ? 'auto' : 'smooth' });
  drawPane();
}
async function drawer(id, i) {
  P = null;
  $('#drawer').innerHTML = '<div class="drawer"><div class="sc" data-a="shut"></div><div class="bx" role="dialog" aria-label="Transcript"><button class="ic cl" data-a="shut" aria-label="Close">' + IC.x + '</button></div></div>';
  $('.cl').focus({ preventScroll: true });
  try { fillPane($('.bx'), await episode(id), i) }
  catch (err) { if (err.down) $('.bx').innerHTML += `<p class="note">${esc(DOWN)}</p>`; else throw err }
}
const shut = () => { if (!$('#drawer').innerHTML) return false; $('#drawer').innerHTML = ''; P = null; return true };

/* ---- saved and recent ------------------------------------------------- */
const desc = x => x.desc || '';
function drawStart() {
  if (DOWN) {
    /* "Star a search to keep it here." is a statement about the operator's
       saved searches, and during an outage kvern does not know what they
       are — it said it anyway, to someone who had three. */
    $('#start').innerHTML = `<p class="note">${esc(DOWN)}</p>`;
    return;
  }
  if (!S.ready) {
    /* Before the first crawl there is nothing to star and nothing to
       remember, and the operator needs to be told where to go. It used to
       live only inside `nil()`, behind the "has a query" gate — so on a
       fresh install nothing mentioned the crawler until you typed something
       (design.md, "States the mockup does not show"). */
    $('#start').innerHTML = '<div class="nil"><h2>Nothing to search yet.</h2>'
      + '<button data-a="go" data-v="crawler">Open the Crawler</button></div>';
    return;
  }
  $('#start').innerHTML =
    `<div><h2>Saved</h2>${S.saved.map((x, i) => `<div class="sv"><button class="m" data-a="usesv" data-i="${i}"><b>${esc(x.q)}</b>${desc(x) ? `<small>${esc(desc(x))}</small>` : ''}</button>${x.new ? `<span class="new num">${x.new} new</span>` : ''}<button class="ic" data-a="unsave" data-i="${i}" aria-label="Remove ${esc(x.q)}">${IC.x}</button></div>`).join('') || '<p class="cnt">Star a search to keep it here.</p>'}</div>`
    + `<div><h2>Recent</h2>${S.rec.map(q => `<button class="rc" data-a="try" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>`;
}
/* These three are swallowed deliberately, and they are the only ones.
   `loadSaved` and `loadRecent` fill a panel that is allowed to be empty, and
   `remember` is bookkeeping the operator never asked for — a toast about any
   of them would be noise about something nobody did. Every write that
   follows a press says so when it fails. */
const loadSaved = () => api('api/saved').then(r => { S.saved = r.map(x => ({ ...x, off: x.off || [] })) }).catch(() => {});
const loadRecent = () => api('api/recent').then(r => { S.rec = r }).catch(() => {});
const remember = () => {
  const q = S.q.trim();
  if (!q || S.rec[0] === q) return;
  S.rec = [q, ...S.rec.filter(x => x !== q)].slice(0, 7);
  send('api/recent', 'POST', { q }).catch(() => {});
};
const setQ = (q, f, sort, off) => {
  S.q = q; $('#q').value = q;
  S.off = new Set(off || []); S.open.clear(); FOLD.clear();
  if (f) S.f = structuredClone(f);
  if (sort) S.sort = sort;
  if (S.v === 'search') { search(false, true); pushState() } else go('search');
};

/* ---- library ---------------------------------------------------------- */
let LIB = { counts: {}, cats: [], shows: [] };
async function drawLib() {
  const p = new URLSearchParams();
  if (S.lib.q) p.set('q', S.lib.q);
  if (S.lib.cat) p.set('cat', S.lib.cat);
  p.set('state', S.lib.st);
  try { LIB = await api('api/shows?' + p) }
  catch (err) { if (err.down) { $('#posters').innerHTML = `<p class="note">${esc(DOWN)}</p>`; return } throw err }
  $('#lcat').innerHTML = (S.lib.cat ? catName(S.lib.cat) : 'All categories') + IC.dn;
  $('#lseg').innerHTML = ['all', ...Object.keys(ST).filter(k => !['fail', 'wait'].includes(k))]
    .map(k => `<button data-a="lst" data-k="${k}" aria-pressed="${S.lib.st === k}">${k === 'all' ? '' : `<span class="dot" style="--c:${ST[k][1]}"></span>`}${k === 'all' ? 'All' : ST[k][0]}<small class="num">${LIB.counts[k] || 0}</small></button>`).join('');
  $('#posters').innerHTML = LIB.shows.map(s =>
    `<button class="pst${s.st === 'sub' ? '' : ' off'}" data-a="show" data-id="${esc(s.id)}"><div class="im">${art(s)}</div><b>${esc(s.t)}</b><small class="num">${s.st === 'sub' ? `${esc(s.cat || '')}, ${s.subs} of ${s.eps}` : `<span class="dot" style="--c:${(ST[s.st] || ST.wait)[1]}"></span>${(ST[s.st] || ST.wait)[0]}`}</small></button>`
  ).join('') || '<p class="cnt">No shows here.</p>';
}

/* ---- show page -------------------------------------------------------- */
let SHOW = null;
async function drawShow() {
  try { SHOW = await api(`api/show/${encodeURIComponent(S.show)}`) }
  catch (err) { if (err.down) { $('#v-show').innerHTML = `<p class="note">${esc(DOWN)}</p>`; return } throw err }
  const s = SHOW.show, k = s.st, ig = k === 'ign', any = SHOW.seasons.some(x => x.eps.some(e => e.lines));
  const years = s.y && s.y[0] ? (s.y[0] === s.y[1] ? s.y[0] : s.y.join('–')) : '';
  $('#v-show').innerHTML =
    `<button class="back" data-a="back">${IC.lf}${S.from === 'search' ? 'Search' : 'Library'}</button>`
    + `<div class="hero"><div class="big${k === 'sub' ? '' : ' off'}" style="view-transition-name:poster">${art(s)}</div><div><h1>${esc(s.t)}</h1><p class="d">${esc(s.d || '')}</p><p class="k num">${esc(s.cat || '')}${years ? ', ' + years : ''}${s.orig ? `, original title ${esc(s.orig)}` : ''}${s.nn ? ', Nynorsk' : ''}</p><div class="btns">${any && !ig ? `<button class="btn p" data-a="inshow">${IC.find}Search this show</button>` : ''}<button class="btn" data-a="nrk">${IC.out}Open at NRK</button><button class="btn" data-a="ign" data-id="${esc(s.id)}">${ig ? 'Stop ignoring' : IC.off + 'Ignore'}</button></div></div></div>`
    + SHOW.seasons.map(se => `<h2 class="ssn">${se.n > 1900 ? se.n : 'Season ' + se.n}</h2>` + se.eps.map(e => {
      const c = e.lines, st = ST[e.st] || ST.wait;
      return `<div class="ep${c ? ' can' : ''}" ${c ? `data-a="read" data-e="${esc(e.id)}" tabindex="0" role="button"` : ''}><span class="dot" style="--c:${st[1]}"></span><span class="n num">${dated(e) ? epd(e) : 'E' + e.en}</span><span class="tt">${c ? esc(e.line || '') : st[0]}${e.note ? `<small class="num">${esc(e.note)}</small>` : c && (e.st === 'ign' || e.st === 'exp') ? `<small>${e.st === 'ign' ? 'Ignored' : 'Expired at NRK, subtitles kept'}</small>` : ''}</span><span class="r num">${e.m || '?'} min</span>${c ? `<span class="r num">${c} lines</span>` : e.st === 'soon' ? '<span></span>' : `<span class="x2"><button class="btn sm" data-a="again" data-e="${esc(e.id)}">Check again</button></span>`}</div>`;
    }).join('')).join('');
}

/* ---- crawler ---------------------------------------------------------- */
const LG = { s: ['Subtitled', '--acc'], n: ['No subtitles', '--none'], g: ['Norway only', '--geo'], f: ['Failed', '--bad'], w: ['Waiting', '--wait'] };
let CR = null, crawlTimer = null;

async function loadCrawler() {
  try { CR = await api('api/crawler'); CRDOWN = null }
  catch (err) {
    if (!err.down) throw err;
    /* NOT a silent `return`. Leaving the last answer on screen presented the
       numbers, the "now crawling" line, the map and the history as CURRENT
       while the database was gone — the quietly-wrong state the spec's "every
       page SHALL say what is unavailable in one line" exists to remove. */
    CR = null; CRDOWN = DOWN;
  }
}
let CRDOWN = null;
function crawlerUnavailable() {
  if (!CRDOWN) return false;
  $('#cdone').textContent = ''; $('#cof').textContent = '';
  $('#cnow').textContent = CRDOWN;
  $('#cpause').textContent = '';
  $('#eta').textContent = ''; $('#rpsv').textContent = '';
  $('#lg').innerHTML = ''; $('#field').innerHTML = '';
  $('#runs').innerHTML = `<p class="note">${esc(CRDOWN)}</p>`;
  $('#next').textContent = '';
  document.body.classList.add('idle');
  $$('[data-pc]').forEach(e => e.textContent = '');
  return true;
}
const hhmm = iso => { const d = new Date(iso); return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0') };
function etaText(seconds, approx) {
  if (!seconds) return '';
  const h = seconds / 3600, about = approx ? 'about ' : '';
  if (h >= 48) return `${about}${Math.round(h / 24)} days left`;
  if (h >= 1) return `${about}${Math.round(h)} hours left`;
  return `${about}${Math.max(1, Math.round(h * 60))} min left`;
}
function drawNums() {
  if (!CR) return;
  $('#cdone').innerHTML = nf(CR.done).split(' ').join('<span class="tg"></span>');
  $('#cof').textContent = `of ${CR.approx ? 'about ' : ''}${nf(CR.total)} programmes`;
  $('#cnow').textContent =
    !CR.started && !CR.trial ? 'Not started yet'
      : CR.throttled_until ? `NRK asked to slow down, continues at ${hhmm(CR.throttled_until)}`
        : !CR.alive ? 'Crawler is not running'
          : CR.trial ? `Trial, ${nf(CR.trial.done)} of ${nf(CR.trial.n)}${CR.now ? ' · ' + CR.now : ''}`
          : !CR.working ? (CR.finished ? 'Everything is in' : 'Paused')
            : (CR.now || 'Working');
  $('#rpsv').textContent = `${CR.rps} request${CR.rps === 1 ? '' : 's'} a second`;
  /* The time left is the full crawl's, not the trial's. */
  $('#eta').textContent = CR.trial ? '' : etaText(CR.eta_seconds, CR.approx);
  const r = $('#rps'), at = RP.indexOf(CR.rps);
  if (at >= 0) { r.value = at; r.style.setProperty('--p', at / (RP.length - 1) * 100 + '%') }
  /* Start / Pause / Resume — and nothing to press once it is all in. The
     button used to read "Pause" over a finished crawl, which did nothing. */
  const done = !CR.trial && CR.finished;
  $('#cpause').textContent = CR.trial ? 'Stop trial' : !CR.started ? 'Start' : done ? '' : CR.working ? 'Pause' : 'Resume';
  $('#cpause').hidden = done;
  millTurns(!!CR.working && CR.alive);
  $$('[data-pc]').forEach(e => e.textContent = CR.percent === null ? '' : CR.percent + '%');
}
const RP = [.5, 1, 1.5, 2, 3, 4];
/* The mill in the logo turns while the crawler works, on EVERY page — the
   class lives on <body>, which every page shares. It used to be set only by
   `drawNums`, i.e. only on the crawler page, so Search, Library and Settings
   span the mill regardless of paused, dead or not yet started. */
const millTurns = on => document.body.classList.toggle('idle', !on);
function drawLg() {
  if (!CR) return;
  $('#lg').innerHTML = Object.entries(LG).map(([k, [t, v]]) =>
    `<button data-a="dim" data-k="${k}" aria-pressed="${S.dim === k}"><span class="dot" style="--c:var(${v})"></span>${t}<b>${nf(CR.counts[k] || 0)}</b></button>`).join('');
}
function drawField() {
  if (!CR) return;
  $('#field').className = S.dim ? 'dim-' + S.dim : '';
  $('#field').innerHTML = CR.field.map(c => {
    const cells = [...(c.cells || '')];
    const squares = Math.max(cells.length, Math.ceil(c.total / 100));
    const next = CR.running && c.done < c.total && cells.length < squares;
    return `<div class="cat${c.on || c.done ? '' : ' offc'}" data-c="${esc(c.c)}"><span class="nm">${esc(c.t || c.c)}</span><div class="cells" aria-hidden="true">${Array.from({ length: squares }, (_, i) => `<i class="${cells[i] || (next && i === cells.length ? 'c' : '')}"></i>`).join('')}</div><span class="pt">${c.on ? (c.done >= c.total && c.total ? 'done' : c.pct + '%') : 'off'}</span></div>`;
  }).join('');
}
function drawRuns() {
  if (!CR) return;
  const mx = Math.max(1, ...CR.runs.map(r => r.n));
  $('#runs').innerHTML = CR.runs.map((r, i) =>
    `<div class="run${S.openRuns.has(r.id) ? ' open' : ''}"><button data-a="runx" data-i="${r.id}" aria-expanded="${S.openRuns.has(r.id)}"><span class="w2 num">${esc(r.d)}</span><span class="w1">${esc(r.k)}</span><span class="w3">${r.n ? `<i style="width:${Math.max(2, r.n / mx * 52)}%"></i>${nf(r.n)} lines` : ''}</span><span class="w4 num${r.bad ? ' bad' : ''}">${r.bad ? r.bad + ' failed' : esc(r.m)}</span>${IC.dn}</button><div class="dt"><div><ul class="dl">${r.items.map(x => `<li><span>${esc(x[0])}</span><span class="num">${esc(x[1])}</span></li>`).join('')}${r.bad ? `<li><button class="btn sm" data-a="retry" data-i="${r.id}">Try failed again</button></li>` : ''}</ul></div></div></div>`).join('')
    || '<p class="cnt">Nothing has run yet.</p>';
  $('#next').textContent = CR.next ? `Next check tonight at ${CR.next}` : 'Nightly check is off';
}
S.openRuns = new Set();
const drawCrawl = async () => {
  await loadCrawler();
  if (crawlerUnavailable()) return;
  drawNums(); drawLg(); drawField(); drawRuns();
};

/* The numbers update by themselves (spec "Live numbers"): fast while the
   crawler page is open, slow elsewhere — the navigation only needs the
   percentage. Paused entirely in a hidden tab, so a forgotten tab is not a
   request every two seconds for a day. */
function pollCrawler() {
  clearTimeout(crawlTimer);
  const tick = async () => {
    if (!document.hidden) {
      await loadCrawler();
      if (S.v === 'crawler') { if (!crawlerUnavailable()) { drawNums(); drawLg(); drawField(); drawRuns() } }
      else if (CR) {
        millTurns(!!CR.working && CR.alive);
        $$('[data-pc]').forEach(e => e.textContent = CR.percent === null ? '' : CR.percent + '%');
      } else millTurns(false);
    }
    crawlTimer = setTimeout(tick, S.v === 'crawler' ? 2000 : 20000);
  };
  crawlTimer = setTimeout(tick, S.v === 'crawler' ? 1200 : 20000);
}

/* ---- settings --------------------------------------------------------- */
const sw = (a, on, l, x = '') => `<button class="sw" role="switch" aria-checked="${on}" aria-label="${l}" data-a="${a}" ${x}></button>`;
const sg = (a, v, o) => `<div class="sgm" role="group">${(Array.isArray(o) ? o : Object.entries(o)).map(([k, t]) => `<button data-a="${a}" data-k="${k}" aria-pressed="${String(v) === String(k)}">${t}</button>`).join('')}</div>`;
/* `data-c` is NRK's category id — every route keys on it — and the text is
   its name. They differ for real data (`drama` / `Drama`). */
const ordl = w => `<ul class="ordl" data-w="${w}">${S.cats[w].map(c => `<li class="${c.on ? '' : 'no'}" data-c="${esc(c.c)}"><button class="grip" aria-label="Move ${esc(c.t || c.c)}, use arrow keys">${IC.grip}</button><span class="nm">${esc(c.t || c.c)}</span>${sw('cat', c.on, c.t || c.c, `data-w="${w}" data-c="${esc(c.c)}"`)}</li>`).join('')}</ul>`;

const bytes = n => !n ? '0 B' : n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? Math.round(n / 1e6) + ' MB' : Math.round(n / 1e3) + ' kB';
const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const shortDate = iso => { const d = new Date(iso); return `${d.getDate()} ${MON[d.getMonth()]}` };

function drawOpt() {
  const a = S.archive || {};
  const archiveLine = a.files
    ? `${bytes(a.bytes)} in ${a.files} yearly file${a.files === 1 ? '' : 's'}${a.at ? ', last updated ' + shortDate(a.at) : ''}`
    : 'Nothing archived yet';
  $('#opt').innerHTML = `<h1>Settings</h1>
 <section><h2>Results</h2><div class="or"><div class="l">Show</div>${sg('ogroup', S.group, { true: 'One per show', false: 'Every line' })}</div><div class="or"><div class="l">Sort by</div>${sg('osort', S.sort, { best: 'Best match', newest: 'Newest', shuffle: 'Shuffle' })}</div><div class="or"><div class="l">Open at NRK</div>${sg('olead', S.lead, { 0: 'On the line', 3: '3 s before', 6: '6 s before' })}</div></section>
 <section><h2>Categories</h2><div class="two"><div><h3>Order in results</h3>${ordl('search')}</div><div><h3>Order of download</h3>${ordl('crawl')}</div></div></section>
 <section><h2>Crawler</h2><div class="or"><div class="l">Check for new programmes every night</div>${S.night ? `<input class="tin" type="time" id="otime" value="${S.time}" aria-label="Time">` : ''}${sw('onight', S.night, 'Nightly check')}</div><div class="or"><div class="l">Speed</div>${sg('orps', S.rps, [[.5, '½'], [1, '1'], [2, '2'], [4, '4']])}<span class="cnt">requests a second</span></div><div class="or"><div class="l">Fetch new subtitles again after a week<small>Live subtitles are often corrected later</small></div>${sw('oreread', S.reread, 'Fetch again after a week')}</div><div class="or"><div class="l">Recheck Norway-only shows every month</div>${sw('orecheck', S.recheck, 'Recheck Norway-only shows')}</div></section>
 <section><h2>Ignored</h2>${S.ignored.map(x => `<div class="or"><div class="l">${esc(x.t)}<small>${esc(x.k)}</small></div><button class="btn sm" data-a="restore" data-w="${x.w}" data-id="${esc(x.id)}">Restore</button></div>`).join('') || '<div class="or"><div class="l cnt">Nothing is ignored</div></div>'}</section>
 <section><h2>Backup</h2><div class="or"><div class="l">Subtitle archive<small class="num">${esc(archiveLine)}</small></div><button class="btn sm" data-a="bak" ${a.state === 'working' ? 'disabled' : ''}>${a.state === 'working' ? 'Backing up' : 'Back up now'}</button>${a.files ? '<a class="btn sm" href="api/backup/download" download>Download</a>' : ''}</div></section>`;
}

function applySettings(body) {
  S.group = body.group; S.sort = body.sort; S.lead = body.lead;
  S.night = body.night; S.time = body.time; S.rps = body.rps;
  S.reread = body.reread; S.recheck = body.recheck;
  S.cats = body.cats; S.ignored = body.ignored; S.archive = body.archive;
}
/* The server's answer is the new state, not the click. A failed write used
   to leave `S` holding a value the server never stored — the page then built
   NRK links with a lead nobody had saved — so a failure re-reads what IS
   stored and says so. */
const patch = body => send('api/settings', 'PATCH', body)
  .then(r => { applySettings(r); drawOpt() })
  .catch(async err => {
    const now = await api('api/settings').catch(() => null);
    if (now) { applySettings(now); drawOpt() }
    toast(err.down ? DOWN : 'That setting was not saved');
  });

/* Drag to reorder; arrow keys do the same. The mockup's own handler, with
   the order posted at the end of the gesture rather than on every frame. */
function moved(w, order) {
  const before = S.cats[w];
  S.cats[w] = order.map(c => before.find(x => x.c === c) || { c, on: true });
  send('api/settings/categories', 'PUT', { list: w, order })
    .then(() => { if (w === 'search' && S.v === 'search') search(true, true) })
    .catch(err => {
      // The row has already moved on screen; put the list back and say so,
      // rather than leaving an order the next search will not use.
      S.cats[w] = before;
      drawOpt();
      toast(err.down ? DOWN : 'That order was not saved');
    });
}
document.addEventListener('pointerdown', e => {
  const g = e.target.closest('.grip'); if (!g) return;
  e.preventDefault(); g.focus({ preventScroll: true });
  const li = g.closest('li'), ul = li.parentNode, it = [...ul.children], from = it.indexOf(li), h = li.offsetHeight, y0 = e.clientY + scrollY;
  let to = from; g.setPointerCapture(e.pointerId); li.classList.add('drag');
  const mv = v => {
    const d = v.clientY + scrollY - y0;
    li.style.transform = `translateY(${d}px) scale(1.015)`;
    to = Math.max(0, Math.min(it.length - 1, from + Math.round(d / h)));
    it.forEach((x, i) => { if (x !== li) x.style.transform = i > from && i <= to ? `translateY(${-h}px)` : i < from && i >= to ? `translateY(${h}px)` : '' });
  };
  const up = () => {
    g.removeEventListener('pointermove', mv); li.classList.remove('drag');
    it.forEach(x => { x.style.transition = 'none'; x.style.transform = '' });
    if (to !== from) ul.insertBefore(li, to > from ? it[to].nextSibling : it[to]);
    requestAnimationFrame(() => it.forEach(x => x.style.transition = ''));
    moved(ul.dataset.w, [...ul.children].map(x => x.dataset.c));
  };
  g.addEventListener('pointermove', mv);
  g.addEventListener('pointerup', up, { once: true });
  g.addEventListener('pointercancel', up, { once: true });
});

/* ---- popovers and toast ----------------------------------------------- */
let popFor = null; const pop = $('#pop');
function openPop(btn, html) {
  if (popFor === btn && !pop.hidden) { closePop(); return }
  popFor = btn; pop.innerHTML = html; pop.hidden = false;
  const r = btn.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
  let x = r.left, y = r.bottom + 6;
  if (x + w > innerWidth - 12) x = Math.max(12, r.right - w);
  if (y + h > innerHeight - 12) y = Math.max(12, r.top - h - 6);
  pop.style.left = Math.max(12, x) + 'px'; pop.style.top = y + 'px';
}
const closePop = () => { if (pop.hidden) return false; pop.hidden = true; popFor = null; return true };
const mi = (a, t, o = {}) => `<button class="mi" data-a="${a}" ${o.k !== undefined ? `data-k="${esc(o.k)}"` : ''} ${o.c !== undefined ? `role="menuitemcheckbox" aria-checked="${o.c}"` : ''}>${o.c !== undefined ? `<span class="ck${o.rd ? ' rd' : ''}">${IC.ck}</span>` : o.ic || ''}<span class="g">${t}</span>${o.n !== undefined ? `<small>${o.n}</small>` : ''}</button>`;
const refill = html => { const t = pop.scrollTop; pop.innerHTML = html; pop.scrollTop = t };

let FACETS = null;
const facets = async () => {
  FACETS = await api('api/search/facets?' + searchQuery({ group: false, limit: 1 }));
  FACETS.show.forEach(s => FACETNAMES[s.k] = s.t);
  return FACETS;
};
const catPop = () => (FACETS ? S.cats.search.map(c => mi('tcat', esc(c.t || c.c), { k: c.c, c: S.f.cat.includes(c.c), n: (FACETS.cat.find(x => x.k === c.c) || {}).n || 0 })).join('') : '<p class="cnt">…</p>');
const showPop = () => '<input type="text" id="sf" placeholder="Find a show" aria-label="Find a show" autocomplete="off">'
  + (FACETS ? FACETS.show.filter(s => s.n || S.f.show.includes(s.k)).map(s => mi('tshow', esc(s.t), { k: s.k, c: S.f.show.includes(s.k), n: s.n })).join('') : '');
const langPop = () => (FACETS ? [['all', 'Bokmål and Nynorsk'], ['nb', 'Bokmål'], ['nn', 'Nynorsk']]
  .map(([k, t]) => mi('tlang', t, { k, c: S.f.lang === k, rd: 1, n: FACETS.lang[k] })).join('')
  + '<div class="sepl"></div>' + mi('ttr', 'Include translated shows', { c: S.f.tr }) + mi('texp', 'Include expired shows', { c: S.f.exp }) : '');
const sortPop = () => Object.entries(SORTS).map(([k, t]) => mi('tsort', t, { k, c: S.sort === k, rd: 1 })).join('')
  + '<div class="sepl"></div>' + mi('tgroup', 'One line per show', { c: S.group });
const HELP = [['gå på trynet', 'every form, exact first'], ['"gå på trynet"', 'exactly this'], ['*fisk*', 'inside longer words'], ['hund -naboen', 'without a word'], ['kanskje | sikkert', 'either one']];
const helpPop = () => '<div class="hp">' + HELP.map(([q, t]) => `<button data-a="try" data-q="${esc(q)}">${esc(q)}</button><span>${t}</span>`).join('') + '</div><div class="sepl"></div><div class="hp"><kbd>/</kbd><span>search</span><kbd>↑ ↓</kbd><span>move through lines</span><kbd>Enter</kbd><span>open at NRK</span><kbd>S</kbd><span>save this search</span><kbd>X</kbd><span>ignore this show</span></div>';

let menuHit = null;
const rowMenu = h => {
  menuHit = h;
  const title = h.s ? h.s.t : h.show;
  return mi('only', `Only ${esc(title)}`, { ic: IC.find }) + mi('copy', 'Copy line', { ic: IC.copy }) + mi('copyl', 'Copy NRK link', { ic: IC.copy })
    + '<div class="sepl"></div>' + mi('ige', 'Ignore this episode', { ic: IC.off }) + mi('igs', `Ignore ${esc(title)}`, { ic: IC.off });
};

let tt, undo = null;
function toast(t, u) {
  undo = u || null;
  $('#toast').innerHTML = `<span>${esc(t)}</span>${u ? '<button data-a="undo">Undo</button>' : ''}`;
  $('#toast').classList.add('on');
  clearTimeout(tt); tt = setTimeout(() => $('#toast').classList.remove('on'), u ? 6000 : 3200);
}

const redraw = () => ({ search: () => search(true, true), library: drawLib, show: drawShow, crawler: drawCrawl, options: drawOpt })[S.v]();

async function ignore(w, id, title) {
  const scope = w === 's' ? 'show' : 'episode';
  /* The toast says "is ignored" and offers Undo — so it must only appear
     over a write that happened. Swallowing the failure left the show on
     screen behind a toast claiming it had gone. */
  try { await send('api/ignore', 'POST', { scope, id }) }
  catch (err) { toast(err.down ? DOWN : `${title} could not be ignored`); return }
  shut(); S.sel = Math.min(S.sel, Math.max(0, V.length - 2));
  await redraw();
  toast(`${title} is ignored`, async () => {
    try { await send('api/ignore', 'DELETE', { scope, id }) }
    catch (err) { toast(err.down ? DOWN : `${title} could not be restored`); return }
    redraw();
  });
}
const lead = ms => Math.max(0, ms - S.lead * 1000);
const nrkTime = ms => { const s = Math.max(0, lead(ms) / 1000 | 0), h = s / 3600 | 0, m = (s % 3600) / 60 | 0; return (h ? h + 't' : '') + (m ? m + 'm' : '') + s % 60 + 's' };
const link = (prog, ms) => `https://tv.nrk.no/se?v=${encodeURIComponent(prog)}&t=${nrkTime(ms)}`;
const play = (prog, ms) => { remember(); open(link(prog, ms), '_blank', 'noopener') };
const copy = (t, m) => { const d = () => toast(m); navigator.clipboard ? navigator.clipboard.writeText(t).then(d, () => toast(t)) : toast(t) };

/* ---- moving between pages --------------------------------------------- */
const PAGES = ['search', 'library', 'show', 'crawler', 'options'];
function go(v, from, skipPush) {
  const f = () => {
    S.v = v; closePop(); shut();
    PAGES.forEach(p => $('#v-' + p).hidden = p !== v);
    $$('[data-a=go]').forEach(b => b.matches('.wm') || (b.dataset.v === (v === 'show' ? 'library' : v) ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current')));
    /* THE SCROLL COMES BACK AFTER THE LIST DOES. `redraw()` is async — the
       library's posters arrive from the API — so scrolling here scrolled a
       document that was still one screen tall, and Back always landed at the
       top (criterion 23). The mockup had its whole catalogue in memory and
       could scroll immediately; this cannot, so it waits for the thing it is
       scrolling. */
    const drawn = redraw();
    const restore = () => scrollTo(0, v === 'library' && S.libY || 0);
    Promise.resolve(drawn).then(restore, restore);
    restore();
    if (!skipPush) pushState();
    pollCrawler();
  };
  if (document.startViewTransition && !calm) {
    if (from) from.style.viewTransitionName = 'poster';
    const t = document.startViewTransition(() => { if (from) from.style.viewTransitionName = ''; f() });
    t.finished.catch(() => { });
  } else f();
}

/* ---- events ----------------------------------------------------------- */
const A = {
  go: b => go(b.dataset.v), noop() { },
  clear() { remember(); setQ('', F0()); $('#q').focus() },
  async star() {
    /* ACT ON WHAT IS SAVED, not on what this tab last saw. Saved searches
       are the server's and are shared with the phone (spec: "Both SHALL be
       the same on every device"), so a row removed elsewhere left this tab
       issuing a DELETE for an id that no longer exists — a 404 the page then
       had to paper over. One GET before a press nobody makes twice a second
       is cheaper than reconciling afterwards. */
    await loadSaved();
    const i = S.saved.findIndex(same);
    if (i >= 0) {
      const x = S.saved[i];
      /* A 404 means the row is already gone — removed in another tab or on
         the phone — which IS the end state the press asked for, so the list
         is simply re-read. Anything else is a failure and is said: this used
         to be swallowed, so a star press over a stale list reported
         "Removed from saved" having removed nothing. */
      try { await send(`api/saved/${x.id}`, 'DELETE') }
      catch (err) {
        if (err.status !== 404) {
          await loadSaved(); starState(); drawStart();
          toast(err.down ? DOWN : 'That could not be removed');
          return;
        }
      }
      await loadSaved(); starState(); drawStart();
      toast('Removed from saved', async () => {
        try { await send('api/saved', 'POST', { q: x.q, off: x.off, f: x.f, sort: x.sort }) }
        catch (err) { toast(err.down ? DOWN : 'That could not be put back'); return }
        await loadSaved(); starState(); drawStart();
      });
    } else {
      try { await send('api/saved', 'POST', { q: S.q.trim(), off: [...S.off], f: S.f, sort: S.sort }) }
      catch (err) { toast(err.down ? DOWN : 'That could not be saved'); return }
      await loadSaved(); starState(); drawStart(); toast('Saved');
    }
  },
  help: b => openPop(b, helpPop()),
  try: b => { closePop(); setQ(b.dataset.q, F0(), 'best') },
  form(b) { const w = b.dataset.w; S.off.has(w) ? S.off.delete(w) : S.off.add(w); pushState(true); search(false, true) },
  async fcat(b) { openPop(b, '<p class="cnt">…</p>'); await facets(); if (popFor === b) refill(catPop()) },
  async fshow(b) { openPop(b, '<p class="cnt">…</p>'); await facets(); if (popFor === b) refill(showPop()) },
  async flang(b) { openPop(b, '<p class="cnt">…</p>'); await facets(); if (popFor === b) refill(langPop()) },
  fsort: b => openPop(b, sortPop()),
  async tcat(b) { const a = S.f.cat, k = b.dataset.k; S.f.cat = a.includes(k) ? a.filter(x => x !== k) : [...a, k]; pushState(true); await doSearch(); await facets(); refill(catPop()) },
  async tshow(b) { const a = S.f.show, k = b.dataset.k; S.f.show = a.includes(k) ? a.filter(x => x !== k) : [...a, k]; pushState(true); await doSearch(); await facets(); refill(showPop()) },
  async tlang(b) { S.f.lang = b.dataset.k; pushState(true); await doSearch(); await facets(); refill(langPop()) },
  async ttr() { S.f.tr = !S.f.tr; pushState(true); await doSearch(); await facets(); refill(langPop()) },
  async texp() { S.f.exp = !S.f.exp; pushState(true); await doSearch(); await facets(); refill(langPop()) },
  async tsort(b) {
    S.sort = b.dataset.k;
    if (S.sort === 'shuffle') await send('api/settings/reshuffle', 'POST').catch(() => { });
    pushState(); closePop(); search(false, true);
  },
  tgroup() { S.group = !S.group; patch({ group: S.group }); search(false, true); refill(sortPop()) },
  unf(b) { const k = b.dataset.k; if (k === 'lang') { S.f.lang = 'all'; S.f.tr = false } else S.f[k] = F0()[k]; closePop(); pushState(); search(false, true) },
  relax(b) {
    const k = b.dataset.k;
    if (k.startsWith('q:')) { setQ(k.slice(2)); return }
    if (k.endsWith('+')) S.f[k.slice(0, -1)] = true; else S.f[k] = F0()[k];
    pushState(); search(false, true);
  },
  pick(b) { const n = +b.dataset.n; select(n); if (!wide()) { const h = V[n]; drawer(h.prog, h.i) } },
  play: b => play(b.dataset.e, lineMs(b)),
  async fold(b) {
    const id = b.dataset.id;
    if (S.open.has(id)) { S.open.delete(id) }
    else {
      S.open.add(id);
      if (!FOLD.has(id)) {
        b.textContent = '…';
        /* The show's further lines, in the same ranked order. Asked for with
           the show as the only filter, which is exactly when the server
           stops grouping (spec "One per show or every line"). */
        const body = await api('api/search?' + searchQuery({ show: [id], group: false, limit: 31 })).catch(() => null);
        if (!body) { S.open.delete(id); drawHits(); return }
        Object.assign(REFS.shows, body.refs.shows); Object.assign(REFS.eps, body.refs.eps);
        FOLD.set(id, body.rows.slice(1).map(r => {
          const h = { ...r, l: { t: r.t, ms: r.ms }, e: body.refs.eps[r.prog], s: body.refs.shows[r.show], i: r.i };
          h.at = mk(h.l); return h;
        }));
      }
    }
    const keep = V[S.sel];
    drawHits();
    S.sel = Math.max(0, V.indexOf(keep));
    select(S.sel);
    const g = $('#fold-' + CSS.escape(id));
    if (g && S.open.has(id)) { g.classList.remove('open'); g.offsetHeight; g.classList.add('open') }
  },
  more() { S.max += 40; search(true, true) },
  rowm: b => openPop(b, rowMenu(V[+b.dataset.n])),
  panem: b => openPop(b, rowMenu({ prog: P.e.id, show: P.e.show.id, s: P.e.show, e: P.e, i: P.i, l: P.e.lines[P.i] })),
  only() { closePop(); shut(); S.f.show = [menuHit.show]; if (S.v === 'search') { pushState(); search(false, true) } else go('search') },
  copy() { closePop(); copy(menuHit.l.t, 'Line copied') },
  copyl() { closePop(); copy(link(menuHit.prog, menuHit.l.ms), 'Link copied') },
  ige() { closePop(); ignore('e', menuHit.prog, `${menuHit.s ? menuHit.s.t : menuHit.show} ${epn(menuHit.e)}`) },
  igs() { closePop(); ignore('s', menuHit.show, menuHit.s ? menuHit.s.t : menuHit.show) },
  undo() { $('#toast').classList.remove('on'); undo && undo() },
  line(b) { const bx = b.closest('.pane,.bx'); fillPane(bx, P.e, +b.dataset.j) },
  rail(b, e) {
    const r = b.getBoundingClientRect(), ms = (e.clientX - r.left) / r.width * (P.e.m || 1) * 6e4;
    const hs = P.e.lines.map((l, j) => [Math.abs(l.ms - ms), j]).sort((a, c) => a[0] - c[0]);
    fillPane(b.closest('.pane,.bx'), P.e, hs[0][1]);
  },
  word(b) { const w = b.textContent.toLowerCase(); if (getSelection().toString()) return; remember(); shut(); setQ(w, F0(), 'best'); scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' }) },
  shut,
  async usesv(b) {
    const x = S.saved[+b.dataset.i];
    // Resetting "N new" failing is not worth refusing to open the search —
    // but it must not go unsaid either, or the badge comes back for ever.
    await send(`api/saved/${x.id}/open`, 'POST').catch(err => {
      if (err.status !== 404) toast(err.down ? DOWN : 'That search is still marked new');
    });
    x.new = 0;
    setQ(x.q, x.f, x.sort, x.off);
  },
  async unsave(b) {
    const x = S.saved[+b.dataset.i];
    try { await send(`api/saved/${x.id}`, 'DELETE') }
    catch (err) {
      if (err.status !== 404) {
        await loadSaved(); drawStart(); starState();
        toast(err.down ? DOWN : 'That could not be removed');
        return;
      }
    }
    await loadSaved(); drawStart(); starState();
    toast('Removed from saved', async () => {
      try { await send('api/saved', 'POST', { q: x.q, off: x.off, f: x.f, sort: x.sort }) }
      catch (err) { toast(err.down ? DOWN : 'That could not be put back'); return }
      await loadSaved(); drawStart(); starState();
    });
  },
  lst(b) { S.lib.st = b.dataset.k; pushState(); drawLib() },
  lcat: b => openPop(b, mi('slcat', 'All categories', { k: '', c: !S.lib.cat, rd: 1 }) + (LIB.cats || []).map(c => mi('slcat', esc(c.t || c.c || c), { k: c.c !== undefined ? c.c : c, c: S.lib.cat === (c.c !== undefined ? c.c : c), rd: 1 })).join('')),
  slcat(b) { S.lib.cat = b.dataset.k; closePop(); pushState(); drawLib() },
  show(b) {
    S.from = S.v === 'search' ? 'search' : 'library';
    S.libY = S.v === 'library' ? scrollY : S.libY;
    S.show = b.dataset.id;
    go('show', b.querySelector && b.querySelector('.im'));
  },
  back() { history.length > 1 ? history.back() : go(S.from || 'library') },
  inshow() {
    const s = SHOW.show;
    S.f = { ...F0(), show: [s.id], tr: !!s.tr, exp: s.st === 'exp' };
    S.from = 'show';
    if (!S.q.trim()) { setQ('ikke', S.f) } else go('search');
  },
  nrk() { open(`https://tv.nrk.no/serie/${encodeURIComponent(S.show)}`, '_blank', 'noopener') },
  async ign(b) {
    const id = b.dataset.id, was = SHOW.show.st === 'ign';
    if (was) {
      try { await send('api/ignore', 'DELETE', { scope: 'show', id }) }
      catch (err) { toast(err.down ? DOWN : 'That could not be restored'); return }
      await drawShow(); toast(`${SHOW.show.t} is back in search`);
    } else ignore('s', id, SHOW.show.t);
  },
  async read(b) {
    const id = b.dataset.e;
    const ep = await episode(id).catch(() => null);
    if (ep) drawer(id, ep.lines.length > 12 ? 5 : 0);
  },
  async again(b) {
    const id = b.dataset.e, was = b.textContent;
    b.textContent = 'Checking'; b.disabled = true;
    /* NOT swallowed. A failed POST leaves `recheck_requested_at` null, which
       is exactly the state the polling GET reports as "done" — so the button
       used to print "Still none" / "Still Norway only" for a check that was
       never asked for, indistinguishable from a real answer. */
    try {
      await send(`api/episode/${encodeURIComponent(id)}/check-again`, 'POST');
    } catch (err) {
      b.textContent = was; b.disabled = false;
      toast(err.down ? DOWN : 'Could not ask for a check just now');
      return;
    }
    /* Polled, not waited on: the crawler grants the wish through the ONE
       rate limiter, so the answer arrives when the queue reaches it and not
       a moment sooner (spec "One speed limit covers every request"). */
    for (let i = 0; i < 90; i++) {
      await new Promise(r => setTimeout(r, i < 10 ? 400 : 1500));
      const r = await api(`api/episode/${encodeURIComponent(id)}/check-again`).catch(() => null);
      if (!r) { b.textContent = was; b.disabled = false; toast('Lost touch while checking'); return }
      if (r.state === 'done') {
        b.textContent = r.label;
        if (r.st === 'sub') drawShow();
        return;
      }
    }
    b.textContent = 'Still checking';
    b.disabled = false;
  },
  async pause() {
    const action = CR && CR.trial ? 'trial/stop' : !CR || !CR.started ? 'start' : CR.working ? 'pause' : 'resume';
    try { await send(`api/crawler/${action}`, 'POST') }
    catch (err) { toast(err.down ? DOWN : 'The crawler did not hear that'); return }
    await drawCrawl();
  },
  async check() {
    try { await send('api/crawler/check', 'POST') }
    catch (err) { toast(err.down ? DOWN : 'The crawler did not hear that'); return }
    toast('Checking for new programmes');
  },
  dim(b) { S.dim = S.dim === b.dataset.k ? '' : b.dataset.k; drawLg(); $('#field').className = S.dim ? 'dim-' + S.dim : '' },
  runx(b) {
    const id = +b.dataset.i, open = !S.openRuns.has(id);
    open ? S.openRuns.add(id) : S.openRuns.delete(id);
    b.parentNode.classList.toggle('open', open); b.setAttribute('aria-expanded', open);
  },
  async retry(b) {
    try { await send('api/crawler/retry', 'POST', { run: +b.dataset.i }) }
    catch (err) { toast(err.down ? DOWN : 'The crawler did not hear that'); return }
    toast('Trying the failed ones again');
    await drawCrawl();
  },
  ogroup(b) { S.group = b.dataset.k === 'true'; patch({ group: S.group }) },
  osort(b) { S.sort = b.dataset.k; patch({ sort: S.sort }) },
  olead(b) { S.lead = +b.dataset.k; patch({ lead: S.lead }) },
  orps(b) { S.rps = +b.dataset.k; patch({ rps: S.rps }) },
  onight() { S.night = !S.night; patch({ night: S.night }) },
  oreread() { S.reread = !S.reread; patch({ reread: S.reread }) },
  orecheck() { S.recheck = !S.recheck; patch({ recheck: S.recheck }) },
  cat(b) {
    const w = b.dataset.w, c = b.dataset.c, row = S.cats[w].find(x => x.c === c);
    row.on = !row.on;
    b.setAttribute('aria-checked', row.on); b.closest('li').classList.toggle('no', !row.on);
    send(`api/settings/categories/${encodeURIComponent(c)}`, 'PUT', { list: w, on: row.on })
      .catch(err => {
        row.on = !row.on;
        b.setAttribute('aria-checked', row.on); b.closest('li').classList.toggle('no', !row.on);
        toast(err.down ? DOWN : 'That switch was not saved');
      });
  },
  async restore(b) {
    try { await send('api/ignore', 'DELETE', { scope: b.dataset.w === 's' ? 'show' : 'episode', id: b.dataset.id }) }
    catch (err) { toast(err.down ? DOWN : 'That could not be restored'); return }
    const body = await api('api/settings').catch(() => null);
    if (body) { applySettings(body); drawOpt() }
    toast('Back in search');
  },
  async bak(b) {
    const was = b.textContent;
    b.textContent = 'Backing up'; b.disabled = true;
    try { await send('api/backup', 'POST') }
    catch (err) {
      b.textContent = was; b.disabled = false;
      toast(err.down ? DOWN : 'The backup was not started');
      return;
    }
    for (let i = 0; i < 120; i++) {
      await new Promise(r => setTimeout(r, 1000));
      const body = await api('api/settings').catch(() => null);
      if (!body) break;
      if (body.archive.state !== 'working') { applySettings(body); drawOpt(); return }
    }
    drawOpt();
  },
};
const lineMs = b => {
  const n = b.closest('.hit'); if (n) return V[+n.dataset.n].l.ms;
  return P.e.lines[+b.dataset.i].ms;
};

document.addEventListener('click', e => {
  const b = e.target.closest('[data-a]');
  if (!pop.hidden && !pop.contains(e.target) && !(b && b === popFor)) closePop();
  if (b) Promise.resolve(A[b.dataset.a](b, e)).catch(err => { if (!err.down) throw err; toast(DOWN) });
});
$('#qf').addEventListener('submit', e => { e.preventDefault(); remember(); $('#q').blur() });
$('#q').addEventListener('input', e => { S.q = e.target.value; S.off.clear(); S.open.clear(); FOLD.clear(); pushState(true); search() });
$('#lq').addEventListener('input', e => { S.lib.q = e.target.value; drawLib() });
$('#rps').addEventListener('input', e => {
  S.rps = RP[e.target.value];
  if (CR) { CR.rps = S.rps; drawNums() }
  patch({ rps: S.rps });
});
document.addEventListener('input', e => {
  if (e.target.id === 'sf') { const q = e.target.value.toLowerCase(); pop.querySelectorAll('.mi').forEach(m => m.hidden = !m.textContent.toLowerCase().includes(q)) }
  if (e.target.id === 'otime' && e.target.value) { S.time = e.target.value; patch({ time: S.time }) }
});
{
  const y = $('#yrs'); let a = null, was = '';
  const at = e => { const r = y.getBoundingClientRect(), [Y0, Y1] = S.span; return Y0 + Math.max(0, Math.min(Y1 - Y0, Math.floor((e.clientX - r.left) / r.width * (Y1 - Y0 + 1)))) };
  y.addEventListener('pointerdown', e => { a = at(e); was = JSON.stringify(S.f.y); y.setPointerCapture(e.pointerId) });
  y.addEventListener('pointermove', e => {
    if (a === null) return;
    const b = at(e);
    if (b !== a || S.f.y && was !== JSON.stringify(S.f.y)) { S.f.y = [Math.min(a, b), Math.max(a, b)]; drawYears() }
  });
  y.addEventListener('pointerup', e => {
    if (a === null) return;
    const b = at(e);
    if (a === b) S.f.y = was === JSON.stringify([a, a]) ? null : [a, a];
    a = null; pushState(); search(false, true);
  });
  y.addEventListener('pointercancel', () => a = null);
}
document.addEventListener('keydown', e => {
  const t = e.target, inp = t.matches('input'), g = t.closest('.grip');
  if (g && /^Arrow(Up|Down)$/.test(e.key)) {
    e.preventDefault();
    const li = g.closest('li'), n = e.key === 'ArrowUp' ? li.previousElementSibling : li.nextElementSibling;
    if (n) { e.key === 'ArrowUp' ? n.before(li) : n.after(li); g.focus(); moved(li.parentNode.dataset.w, [...li.parentNode.children].map(x => x.dataset.c)) }
    return;
  }
  if (e.key === 'Escape') { if (closePop() || shut()) return; if (t.id === 'q') { t.value ? setQ('') : t.blur() } return }
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === '/' && !inp) { e.preventDefault(); if (S.v !== 'search') go('search'); setTimeout(() => { $('#q').focus(); $('#q').select() }, 30); return }
  if (t.matches('.ep') && e.key === 'Enter') { t.click(); return }
  if (S.v !== 'search' || !V.length || !S.q.trim() || inp && t.id !== 'q' || !pop.hidden) return;
  if (e.key === 'ArrowDown' || !inp && e.key === 'j') { e.preventDefault(); select(S.sel + 1, 'key') }
  else if (e.key === 'ArrowUp' || !inp && e.key === 'k') { e.preventDefault(); select(S.sel - 1, 'key') }
  else if (!inp && !t.matches('button') && e.key === 'Enter') { const h = V[S.sel]; h && !h.exp && play(h.prog, h.l.ms) }
  else if (!inp && e.key === 's') A.star();
  else if (!inp && e.key === 'x') { const h = V[S.sel]; h && ignore('s', h.show, h.s ? h.s.t : h.show) }
});
let rw = wide();
addEventListener('resize', () => { if (rw !== wide()) { rw = wide(); shut(); if (S.v === 'search') drawPane() } });
addEventListener('popstate', () => { readState(); boot(true) });
addEventListener('visibilitychange', () => { if (!document.hidden) pollCrawler() });

/* ---- boot ------------------------------------------------------------- */
async function boot(again) {
  if (!again) {
    try {
      const body = await api('api/boot');
      applySettings(body.settings);
      S.span = body.span;
      S.ready = body.index_ready;
    } catch (err) { if (!err.down) throw err }
    await Promise.all([loadSaved(), loadRecent()]);
  }
  /* THE ADDRESS WINS, and it has to be read AFTER the stored settings:
     `applySettings` sets `S.sort` to the operator's default, so reading the
     URL first meant `?sort=newest` was silently replaced by it and a shared
     address did not reproduce the search it named (spec "Every search has an
     address"). Everything `readState` sets is either in the URL or falls
     back to what the settings just put there. */
  readState();
  $('#q').value = S.q;
  PAGES.forEach(p => $('#v-' + p).hidden = p !== S.v);
  $$('[data-a=go]').forEach(b => b.matches('.wm') || (b.dataset.v === (S.v === 'show' ? 'library' : S.v) ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current')));
  await redraw();
  pollCrawler();
  /* "/kvern/ without a query opens the Saved and Recent view with the box
     focused" (design.md). Only on a wide screen: focusing it on a phone
     opens the keyboard over the page the operator just asked for. */
  if (S.v === 'search' && !S.q && wide()) $('#q').focus();
}
boot();

/* Installable on the phone (task 4.8). The service worker caches nothing and
   serves nothing — see ui/sw.js — but a registered one with a fetch handler
   is what the platform still wants before it will offer to install a page,
   so registering it is the difference between "installable" being true and
   being hoped for. Deliberately last and deliberately quiet: a browser with
   no service workers, or a page opened over plain http from somewhere other
   than localhost, simply does not get the install prompt. */
if ('serviceWorker' in navigator) {
  addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
}
