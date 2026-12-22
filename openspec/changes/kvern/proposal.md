# kvern

## Why

The operator learns Norwegian from real speech, and NRK's subtitles are the best corpus of it: professional, timed, and linked to a programme you can open at that second. No tool searches them. `BACKLOG.md` ("/tts and /links nrk.tv") asks for a separate service that indexes and searches the NRK TV corpus.

This is private, personal learning and research use, and the operator has NRK's permission (2026-12-22).

## What Changes

- **A new project, kvern** ("mill"): directory `kvern/`, services `kvern-backend` (API and UI) and `kvern-crawler`, URL prefix `/kvern/`, database and role `kvern`. It follows the service standard (D151/D152, D155–D160, D169).
- **It crawls NRK's public TV catalogue and downloads the subtitles of every programme that has them and is available.** Subtitles and catalogue only, never video. No API key.
- **Unavailable programmes stay unavailable and are tracked:** Norway only, no subtitles, expired, upcoming. Nothing tries to get around a block.
- **Search over every subtitle line:**
  - all word forms by default, exact matches first, quotes for exact only; also `*part*`, `-word` and `|`;
  - filters for category, show, years and language; sort by best, newest, oldest or shuffle;
  - results one per show or every line, as a setting;
  - each hit opens NRK a few seconds before the line.
- **Saved searches** with "N new", recent searches, and a URL for every search.
- **Ignore** a show or an episode from any result, with Undo. It disappears from search, counts, saved searches and links.
- **Two independent category lists,** each with its own order and on/off switches: one for results, one for the crawl. The categories come from NRK's data.
- **The crawler has its own page:** live progress that survives restarts, pause, speed with a finish time, a map of what was found, nightly checks, and a history with retry.
- **Library:** every show and episode with its state, full transcripts, "Open at NRK" and "Check again".
- **Backup of all subtitles** as yearly archives, separate from the daily git backup.
- **Last stage: a links API** that smia can call to offer an NRK link for a word.

**The UI is fixed by `mockups/kvern-mockup.html`, approved by the operator on 2026-12-22 ("capture exactly this"), and must be implemented 1-1.** `mockups/screens/` holds the reference screenshots and `mockups/mockup_checks.py` the 72 behaviour checks it passes. `design.md` lists the few places where the mockup stands in for something real.

## Capabilities

### New Capabilities
- `kvern-catalogue`: which shows and episodes NRK has, the state of each one, and how states change over time.
- `kvern-crawler`: how NRK is read: priorities, speed, pausing, resuming, nightly checks, failures and history.
- `kvern-search`: the query language, word forms, ranking, filters, sorting, grouping, ignoring, and saved searches.
- `kvern-ui`: the operator-facing pages, fixed by the approved mockup.
- `kvern-archive`: what is kept, what can be rebuilt, and how it is backed up.
- `kvern-links`: the API that answers a word or phrase with NRK links.

### Modified Capabilities
(none at the root level. The gateway zone, database, health and backup entries are one more instance of `operator-auth`, `shared-database`, `service-standard` and `git-backup`, not a change to them. smia's `links-api` changes in a companion smia change, written when the last stage starts.)

## Impact

- New: `kvern/` (backend, crawler, UI, alembic, tests, compose, override), `libs/icons/kvern.svg`.
- Changed:
  - root `compose.yaml` (`include: ./kvern/compose.yaml`);
  - `postgres/init/bootstrap.sh` (`DATABASES` gains `kvern`, the seventh database);
  - `grind/caddy/Caddyfile` (the `/kvern/*` operator zone) and `grind/caddy/status/index.html`;
  - `libs/jsservice/layout.js` (zone switcher);
  - `backup/entrypoint.sh` and `bin/_check_backup_sources.py` (dump `kvern`, without its rebuildable tables);
  - `docs/02-services.md`, `docs/README.md`, root `README.md` and `CLAUDE.md`.
- New data file: Språkbanken's Norsk Ordbank Nynorsk 2012, next to the Bokmål one in `smia/providers/nbno/`, mounted read-only.
- New dependency: `tantivy` (an embedded search library; no extra service).
- New outbound traffic: `psapi.nrk.no` and `undertekst.nrk.no`, at 1 request per second by default.
- Disk: an estimated 5–10 GB for subtitles, index and archives. The trial crawl measures it.
- **Device plane untouched** (`docs/11`). Mjølnir, stabbur, shadow and ore are untouched.
