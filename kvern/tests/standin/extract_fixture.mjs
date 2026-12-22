#!/usr/bin/env node
/**
 * extract_fixture.mjs — the mockup's own catalogue, lifted out of the mockup.
 *
 * WHY THIS EVALUATES THE MOCKUP INSTEAD OF REIMPLEMENTING IT. Design K16 says
 * the tests run a stand-in that serves "the mockup's own shows, lines and
 * pictures", so that "the same query must then give the same screen in both".
 * The mockup's lines are not all written out: five filler lines before each
 * scene and six after it come out of a seeded Lehmer PRNG (`seed=7`), and a
 * second generator invents two episodes per year in `GEN`. A hand-written
 * Python copy of that PRNG would agree with the mockup only until somebody
 * edits one character of the mockup — and the failure would look like a search
 * bug, not like drift. So this script SLICES the mockup's own source text and
 * runs it verbatim. The only Python that ever sees this data is a reader of
 * `fixture.json`.
 *
 * THE SLICE IS LOCATED, NOT COPIED, for the same reason: the two markers below
 * are the first and last lines of the mockup's data block. If either stops
 * matching, this script fails loudly rather than producing half a catalogue.
 *
 * `document`, `window` and `matchMedia` do not exist in Node. They are not in
 * the slice either: the data block and the `ART` block are pure computation,
 * which is exactly why they can be cut out at these two points. The app block
 * below them (`const $=s=>document.querySelector(s)` …) is never touched.
 *
 * Run:  node kvern/tests/standin/extract_fixture.mjs
 * Out:  kvern/tests/standin/fixture.json  (committed; re-run after any edit to
 *       the mockup — tests/test_standin.py checks the recorded SHA-256 and
 *       tells you to.)
 */

import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = join(HERE, "..", "..", ".."); // kvern/tests/standin -> the monorepo
const MOCKUP = join(ROOT, "openspec", "changes", "kvern", "mockups", "kvern-mockup.html");

// The data block: every show, every episode, every line. Ends with the sort
// that puts a show's episodes in the order the mockup lists them.
const DATA_FROM = "const CATS=[";
const DATA_TO = "SHOWS.forEach(s=>s.eps.sort((a,b)=>b.sn-a.sn||a.en-b.en));";
// The drawn stills. `let gid=0` is part of it: `sky()` closes over that counter
// for its gradient ids, so the slice has to start one line above `const ART=`.
const ART_FROM = "let gid=0;";
const ART_TO = "\n})();";

function slice(html, from, to, { inclusive = true } = {}) {
  const a = html.indexOf(from);
  if (a < 0) throw new Error(`mockup marker not found: ${from}`);
  const b = html.indexOf(to, a);
  if (b < 0) throw new Error(`mockup marker not found after ${from}: ${to}`);
  return html.slice(a, inclusive ? b + to.length : b);
}

const html = readFileSync(MOCKUP, "utf8");
const dataSrc = slice(html, DATA_FROM, DATA_TO);
const artSrc = slice(html, ART_FROM, ART_TO);

// `new Function` rather than `node:vm`: the slice is a plain function body, so
// its `const`s are in scope for the `return` appended here, and nothing else
// from this file is visible to it.
const { CATS, SHOWS, ART } = new Function(
  `${dataSrc}\n${artSrc}\nreturn {CATS, SHOWS, ART};`,
)();

// --- the air date the mockup prints -----------------------------------------
// `epd` in the mockup: `${1+e.en*5%28} ${MON[e.en*7%12]}`. Reproduced here (not
// sliced — it sits down in the app block among `document` calls) so the
// stand-in can serve a `firstTransmissionDate` that makes the real UI print the
// SAME date string. Day is <= 28 by construction, so every date is valid in
// every month.
const MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
const airedOn = (ep) => {
  const day = 1 + ((ep.en * 5) % 28);
  const month = 1 + ((ep.en * 7) % 12);
  return `${String(ep.y).padStart(4, "0")}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
};
const monthName = (ep) => MON[(ep.en * 7) % 12];

// --- the fixture -------------------------------------------------------------
const shows = SHOWS.map((s) => ({
  id: s.id,
  title: s.t,
  cat: s.cat,
  art: s.art,
  description: s.d,
  years: s.y,
  nn: !!s.nn,
  tr: !!s.tr,
  originalTitle: s.orig ?? null,
  // `sub | none | geo | exp | soon` — the mockup's `st`, which is the state it
  // paints the show in. The stand-in's INITIAL world is deliberately not this
  // one; see INITIAL_OVERRIDES in server.py.
  state: s.st,
  // Only `syng`. kvern is not told this by NRK — it is an operator ignore, and
  // MOCKUP_WORLD applies it after the crawl.
  ignoredInMockup: !!s.ign,
}));

const episodes = [];
for (const s of SHOWS) {
  for (const e of s.eps) {
    episodes.push({
      id: e.id,
      show: e.s,
      seasonNumber: e.sn,
      episodeNumber: e.en,
      // The mockup's `dated(e) = e.sn > 1900`: a "season" that is a year, which
      // is how it marks news-style programmes. NRK says the same thing by
      // leaving out `episodeNumber`, which is what the stand-in serves.
      dated: e.sn > 1900,
      year: e.y,
      minutes: e.m,
      state: e.st,
      // The mockup's own wording for a window ("until 3 Mar 2027"); server.py
      // turns it back into an availability window.
      note: e.note ?? null,
      airedOn: airedOn(e),
      // What the mockup prints for a dated episode, kept so a test can assert
      // the real UI prints the same string.
      datedLabel: `${1 + ((e.en * 5) % 28)} ${monthName(e)} ${e.y}`,
      lines: e.lines.map((l) => ({ ms: l.ms, t: l.t })),
    });
  }
}

// Each still as a standalone document the stand-in can serve as a file. The
// mockup inlines the same element string into the page; the only difference is
// the `xmlns`, which an inline SVG inherits and a file must carry. Gradient ids
// (`g1`, `g2`, …) come from the mockup's own counter, so they are unique within
// each file but do not match the numbering of any one mockup render.
const art = {};
for (const name of Object.keys(ART)) {
  art[name] = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90" preserveAspectRatio="xMidYMid slice">${ART[name]()}</svg>`;
}

const fixture = {
  source: {
    file: relative(ROOT, MOCKUP),
    sha256: createHash("sha256").update(html).digest("hex"),
    extracted_by: relative(ROOT, fileURLToPath(import.meta.url)),
  },
  cats: CATS,
  shows,
  episodes,
  art,
};

const out = join(HERE, "fixture.json");
writeFileSync(out, JSON.stringify(fixture, null, 1) + "\n");

const lines = episodes.reduce((n, e) => n + e.lines.length, 0);
console.log(
  `${relative(ROOT, out)}: ${CATS.length} categories, ${shows.length} shows, ` +
    `${episodes.length} episodes, ${lines} lines, ${Object.keys(art).length} stills`,
);
