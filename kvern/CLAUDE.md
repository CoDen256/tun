# CLAUDE.md — kvern/

kvern ("mill") searches what was said on NRK television. Read the root
`CLAUDE.md` first; the ecosystem standards (D151/D152) apply here unchanged.
The change that built it is `openspec/changes/kvern/` (root `openspec/`,
because it adds a project, a database and a gateway zone).

## The rules that matter here

- **The UI is the approved mockup, 1-1.**
  `openspec/changes/kvern/mockups/kvern-mockup.html` is the visual and
  behavioural contract (operator, 2026-12-22: "capture exactly this").
  `ui/app.css` IS that mockup's stylesheet and `ui/app.js` IS its script;
  only the data layer differs (API calls instead of an invented catalogue in
  memory). Every deviation a requirement forced is marked in the code with
  the requirement that forced it, and `design.md`'s "Where the mockup stands
  in for something real" is the complete list. Do not restyle, add copy, or
  "improve" anything visible.
- **TWO PROCESSES, ONE IMAGE** (design K1). `kvern-crawler` writes — NRK, the
  subtitle files, the index; `kvern-backend` serves, read-only. They talk
  through the `settings` row: the UI writes the WANTED state (running,
  paused, speed, order, "check now") and the crawler reads it before every
  request. That is why redeploying the UI never interrupts a two-day crawl
  and why a changed setting applies from the next programme.
- **Nothing contacts NRK except `kvern-crawler`**, and everything it does
  goes through ONE rate limiter — the crawl, the nightly check and "Check
  again" alike (spec `kvern-crawler`, "One speed limit covers every
  request"). A UI route that fetched something itself would break that, so
  the UI only ever writes a wish.
- **Never work around a geo block.** No proxy, no VPN, no foreign exit. A
  Norway-only programme is recorded as Norway-only and rechecked monthly.
- **Three stores, each with one job** (design K2): the files on `kvern_data`
  are the original copy, the `kvern` database holds the catalogue and the
  operator's own rows, and the search index is DISPOSABLE —
  `python -m scripts.rebuild_index` rebuilds it from the other two with no
  request to NRK.
- **Serve before migrate (D157).** `/_health` is 200 only when the schema is
  ready. With the database down every page still loads and says in one line
  what is unavailable; only `/api/*` answers 503. The guard is expressed as
  "protect `/api/`", not as "exempt the page", so a new page route cannot
  fall outside it (P50).
- **One tokeniser, three places.** The browser's `[\p{L}\d]+`,
  `subs/vtt.py`'s `TOKEN_RE` and the index's custom Tantivy tokeniser must
  split a line in exactly the same place, or a yellow mark lands on the wrong
  word. `TOKEN_CHARS` in `subs/vtt.py` is the one definition; a test proves
  it is character-for-character the browser's, and `search/schema.py` spells
  the same class in Rust. Changing it means `INDEX_VERSION` and a rebuild.
- **Device plane:** nothing here touches it.

## Running the tests

`pytest` is the QUICK run — parallel, ~25 s, and it deliberately leaves out
`tests/test_crawler.py` (marked `heavy`). That file is most of what the
crawler promises: resume after a kill, the one rate limiter, 429, the three
passes, the nightly check. **Run `-m heavy` before a release and whenever
`crawl/`, `nrk/` or `search/` changes.** `-m slow` is the 30 M-line speed
measurement.

The suite is SEALED against the outside world (`tests/conftest.py`): a
connection or a DNS lookup to anything but this machine and the compose
network fails loudly. Nothing is marked `network`, and nothing should be
without a reason written down — the operator's permission covers kvern
crawling at one request a second, not a test suite.

## Files

```
app.py              the HTTP surface; API.md is the contract
api/                search, catalogue, crawler, settings, links
search/             schema, parser, matcher (the mockup's own, in Python),
                    engine (the three-tier ranking), index_store, forms
crawl/              the three passes, states, checks, the map of the crawl
nrk/                shapes.py (what NRK's answers look like), client, limiter
subs/               WebVTT parsing, classification (K9/K10), the file store
archive/            the yearly archives (K14)
scripts/            bootstrap (backend), crawler, rebuild_index,
                    import_ordbank, reclassify, backup, restore_archives
ui/                 the approved mockup, implemented
tests/standin/      NRK, for tests: the mockup's own shows and lines, served
                    in NRK's response shapes
```

## Where a guess is still a guess

`nrk/shapes.py` was written WITHOUT contacting NRK — robots.txt blocks AI
agents by name, so the shapes come from yt-dlp, `davidtoska/nrk-klient` and
an old Kodi add-on. Task 8.2 of the change (the operator-authorised trial)
exists to check them against the real thing. Since 2026-12-23 the parsers are
also tested on answers recorded by nrk-klient (`tests/recorded/`); the category
list follows the Kodi add-on, not a recording. Until the trial has passed, every parser treats
an unexpected shape as a failure to record, never as "no subtitles".
