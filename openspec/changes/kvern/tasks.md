# Tasks: kvern

The UI contract is `mockups/kvern-mockup.html`. Sections 1–7 need no contact with NRK: they run against the stand-in from 2.1. **Section 8 contacts NRK and needs the operator's explicit go-ahead.** Section 9 (links) comes last by the operator's decision.

## 1. Project and stack wiring

- [x] 1.1 Create `kvern/` per the service standard: `compose.yaml` with `kvern-backend` (port 5059) and `kvern-crawler` from one image, both with a health check, volume `kvern_data`, and a read-only mount of `../smia/providers/nbno`; `compose.override.yaml` on `127.0.0.1:5059`; Dockerfile, `pytest.ini`, `tests/`, `README.md`, `CLAUDE.md`. Verify: `cd kvern && docker compose --env-file ../.env up` is healthy.
- [x] 1.2 Backend on `libs/pyservice` (serves before it migrates, auth, prefix, icon, health); the crawler waits for the schema and reports its own health from its last heartbeat. Verify: tests cover healthy, database down and recovered.
- [x] 1.3 Add `kvern` to `DATABASES` in `postgres/init/bootstrap.sh`, include it in the root `compose.yaml`, and update the "six databases" comments. Verify: database and role `kvern` exist, and the role cannot connect to `stabbur`.
- [x] 1.4 Gateway zone `/kvern/*`, status-page entry, zone switcher, and `libs/icons/kvern.svg` (the mill from the mockup). Verify: `/kvern/` is refused without the operator credential and served with it.
- [x] 1.5 Standards check. Verify: `bin/check-standards.sh` passes, and the root `docker compose config` publishes no kvern port.
- [x] 1.6 Documentation: `docs/02-services.md`, `docs/README.md`, root `README.md` and `CLAUDE.md` (project table, seven databases). Verify: `grep -rn "six databases"` finds only dated history.

## 2. Catalogue and crawler

- [x] 2.1 Build the NRK stand-in for tests: it serves the mockup's own shows, lines and pictures in the response shapes from `design.md`, and can answer 429, errors, timeouts, empty files and changed files on request. Verify: its own tests check the shapes.
- [x] 2.2 Schema and migration: categories, shows, seasons, programmes with state and progress, runs and their items, settings, saved and recent searches, ignores (by NRK id), word forms. Verify: the migration runs on an empty and on an existing database.
- [x] 2.3 NRK client with the single limiter, `Retry-After`, one retry, and shape checks. Verify: a test measures that crawl, check and "Check again" together stay within the speed, and that a 429 stops all three.
- [x] 2.4 The three passes of design K5, with progress stored in the same transaction as the result, and the estimated total. Verify: a test kills the crawler at random points and ends with the same data as an uninterrupted run, with no programme fetched twice.
- [x] 2.5 Wanted state: start, pause, speed, order and switches apply from the next programme. Verify: tests for reorder, switch off and pause during a crawl.
- [x] 2.6 States of episodes and shows (K11), expiry, ignoring and catching up. Verify: tests for each scenario in `kvern-catalogue`.
- [x] 2.7 Subtitle parsing (one line per cue, markup and entities removed), choice of track, Nynorsk and translation rules (K9, K10), with a command that recomputes them from stored files. Verify: tests with hand-made files, including overlapping cues and an empty file.
- [x] 2.8 Nightly and manual checks, the week-later refetch, the monthly recheck, history rows with details, retry, and the trial run. Verify: tests with a controlled clock for each scenario in `kvern-crawler`.

## 3. Search

- [x] 3.1 Add Språkbanken's Norsk Ordbank Nynorsk 2012 beside the Bokmål file. Confirm its licence on the resource page first; if it does not allow redistribution, keep it out of git and document the download. Import both into the word-form table. Verify: `gikk` gives `gå`, `gått` and `gjekk`; `hunden` gives `hunder` and `hundar`.
- [x] 3.2 Index writer in the crawler, read-only searcher in the backend, replacing a programme's entries when it changes, and the rebuild command that swaps the new index in. Verify: results are identical before and after a rebuild, and search answers during it.
- [x] 3.3 Query parser: words, quotes, `*`, `-`, `|`, and mixtures. Verify: a table of queries and expected matches, including every example from the mockup's `?` list and malformed input such as an unclosed quote.
- [x] 3.4 Ranking, category order and switches, sorts, stable shuffle, grouping with counts, paging. Verify: the test data gives the same order as the mockup for `gå på trynet`, before and after News is moved to the top.
- [x] 3.5 Filters, their counts, lines per year, and the no-hits suggestions. Verify: each count equals the number of results after choosing it.
- [x] 3.6 Saved searches with new-line counts, recent searches, ignore and restore. Verify: tests for each scenario in `kvern-search`.
- [x] 3.7 Speed: generate a corpus of 30 million lines and measure typical and worst queries. Verify: the first page is ready within 300 ms, and the numbers are recorded in `design.md`.

## 4. UI: the mockup, 1-1

- [x] 4.1 Split the mockup into `kvern/ui/` (HTML, CSS, JavaScript), keeping its markup and class names, and serve it with real addresses for pages and searches. Verify: Back and Forward restore search, filters and scroll position.
- [x] 4.2 Search page: forms, years, filters, sort, results, folding, menu, toast with Undo, keyboard, `?` list, saved and recent. Verify: the ported `funcsearch` checks pass.
- [x] 4.3 Context pane and sheet: picture with subtitle, "Open at", strip, transcript, word search. Verify: acceptance 18–21.
- [x] 4.4 Library and show page, including "Check again". Verify: the ported `funclibrary` checks pass.
- [x] 4.5 Crawler page with live numbers, the squares (K12), and the history. Verify: acceptance 26 and 33.
- [x] 4.6 Settings, stored at once. Verify: the ported `funcsettings` checks pass.
- [x] 4.7 The states from `design.md` that the mockup does not show. Verify: a test opens every page in each of them.
- [x] 4.8 Installable on the phone (manifest, icons), like shadow and ore. Verify: the same manifest test they have.
- [x] 4.9 Port `mockups/mockup_checks.py` to `kvern/tests/`. Verify: all 72 checks pass against the real UI on the stand-in's data, in all seven passes.
- [x] 4.10 Compare every screenshot in `mockups/screens/` with the real UI on the same data. Verify: the only differences are those listed in `design.md`.

## 5. Archive and backup

- [x] 5.1 Yearly archives, "Back up now", only changed years, safe replacement, configurable folder. Verify: tests for each scenario in `kvern-archive`.
- [x] 5.2 Import from archives into an empty kvern. Verify: the test compares search results before and after, with the NRK stand-in switched off.
- [x] 5.3 Add `kvern` to the daily dump without its rebuildable tables, and declare their source in `bin/_check_backup_sources.py`. Verify: a backup run in dev writes the dump, it restores, and `bin/check-standards.sh` passes.
- [x] 5.4 Document backup, restore and rebuild in `kvern/README.md`. Verify: the commands run as written.

## 6. Whole-system check

- [ ] 6.1 Every criterion in `acceptance.md` up to section "Links", observed in a headless browser in dev compose by someone other than the implementer.

## 7. Review

- [ ] 7.1 Independent review of the diff against `design.md`, the specs and D151/D152. Verify: every real problem found is fixed.

## 8. Trial against NRK (operator's go-ahead required)

> **NOT RUN.** Nothing in kvern has contacted NRK. The three steps below are
> in `batches/kvern/OPERATOR-CHECKLIST.md` §4 for the operator to run when
> they choose to; until then `nrk/shapes.py` remains what `design.md` says it
> is — a reading of yt-dlp and a community client, not of NRK.

- [ ] 8.1 Ask the operator, then run the trial of 200 programmes. Verify: the history shows the three counts, and no 429 occurred at 1 request per second.
- [ ] 8.2 Check what the design took from other people's code: the category lists (K5), the track labels and the translation rule on the 200 programmes (K9), Nynorsk (K10), artwork addresses, and the response shapes. Verify: the rules are corrected and the results noted in `design.md`.
- [ ] 8.3 Measure disk use per programme and extrapolate to the full crawl. Verify: the estimate and the space needed on the server are in the operator's checklist.

## 9. Links (last stage)

- [x] 9.1 `GET /api/links` per `specs/kvern-links`. Verify: tests for every scenario, and the first link equals the first search result.
- [x] 9.2 Document the endpoint in `docs/02-services.md` and `kvern/README.md`. Verify: the documented call works from another container with `INTERNAL_TOKEN`.

## Workflow follow-up

- Operator: deploy, press Start for the full crawl (about 2 days at 1 request per second), and try the flows in `acceptance.md` on the phone.
- smia companion change (`smia/openspec/`): a link provider that calls `/api/links` and offers kvern's search address when there are hits, and nothing when there are none or kvern does not answer. It amends `links-api`'s "no network call".
- Decide where the yearly archives are copied to, off the server.
