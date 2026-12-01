# Tasks — ore-calst-clone

Prerequisite: `smia/openspec/changes/calst-intonation-trials` is applied, and `smia/providers/calst/calst_intonation.json` is committed, before section 4.4.

## 1. Project skeleton and stack wiring

- [x] 1.1 Create `ore/` per the service standard:
  - `compose.yaml` with service `ore-backend`, `restart: unless-stopped`, a health check, `DATABASE_URL` derived as `<POSTGRES_PASSWORD>_ore`, `INTERNAL_TOKEN` not needed, and read-only binds of `../smia/providers/calst` and `../smia/providers/pygmalion/audio`;
  - `compose.override.yaml` publishing a `127.0.0.1` port;
  - `Dockerfile` (context is the repo root), `pytest.ini` + `tests/`, `CLAUDE.md`, `README.md`, `.env.example` (only if an ore-local value exists).
- [x] 1.2 Backend on `libs/pyservice` (bootstrap serve-before-migrate, operator auth, prefix, icon, healthcheck), with alembic set up for the `ore` database.
- [x] 1.3 Add `ore` to `DATABASES` in `postgres/init/bootstrap.sh` (and to its header comment's count), and include `./ore/compose.yaml` in the root `compose.yaml`.
- [x] 1.4 Gateway: the `/ore/*` operator zone in `grind/caddy/Caddyfile` (`basic_auth`, the same pattern as `/shadow/*`), a status-page entry in `grind/caddy/status/index.html`, the zone switcher, and `libs/icons/ore.svg` (the ear disc from the mockup).
- [x] 1.5 Backup: add `ore` to the dump list in `backup/entrypoint.sh` and the comment in `backup/compose.yaml`.
- [x] 1.6 Verify standalone (`cd ore && docker compose up`) and unified runs. `bin/check-standards.sh` passes. *(Standalone: observed healthy. Unified: `docker compose config` lists ore-backend unpublished, and `/ore/` was verified through the real gateway image in a throwaway project. A real root `up` was not run in dev, because it would attach a second Postgres to the pinned cluster volume. It goes to OPERATOR-CHECKLIST.)*

## 2. Catalogue (ore-corpus)

- [x] 2.1 Load the manifest at boot in the background, behind readiness: in-scope sections only; stable ids (design §3) with the collapse assertion.
- [x] 2.2 Take index: for each word, its local takes by dialect and voice, via `manifest.jsonl` and URL filenames. Missing files are excluded. Oslo fallback.
- [x] 2.3 Pair reconstruction (design §4), plus the committed override file. Unit tests cover the pairs named in the spec, the ≥ 99% coverage, and an override.
- [x] 2.4 Patterns: expose `tonePattern`/`stressPattern` and the tone-1/tone-2 classification; none for contrasts and clusters.
- [x] 2.5 Sound index: map every contrast exercise to its two sounds (from the title and the lesson group) for the home charts and the drawer.
- [x] 2.6 Audio endpoint serving takes from the read-only mount, with long cache headers.

## 3. Results and settings (ore-progress)

- [x] 3.1 Alembic migration: the answers table and the single-row settings store.
- [x] 3.2 API: record an answer; read and update settings.
- [x] 3.3 Derived views: per-exercise accuracy and trend, per-sound accuracy, weak contrasts, confusion grid, history, "By type" including Pronunciation.
- [x] 3.4 Degraded mode: with the database down, drills play, nothing is stored, and the UI shows that results are not being saved.

## 4. UI: implement `mockups/ore-mockup.html` 1-1

- [x] 4.1 Shell: themes, desktop and phone layouts, navigation (Practice / Progress / Settings), ⌘K search palette.
- [x] 4.2 Home: vowel and consonant charts with accuracy rings, the four tiles, and the drawer (toggle, switch, Esc, scrim; no hover preview).
- [x] 4.3 Exercise page: modes, pairs with play and contour, unpaired words, voices pool, accuracy ring and trend.
- [x] 4.4 Intonation page: 3×3 group grids (rows, headers and cells all playable; correct marks as the data says).
- [x] 4.5 Drills: Identify (pair or set), Match (A, B, then X; word labels), Write it (diff, æøå, partner detection), Tone sketch, Record & compare (contour with the reference; three self-grades), Focus, Which question?
- [x] 4.6 Contour sketches after every answer in word-accent and stress drills (spec "Contour sketches…").
- [x] 4.7 Round summary, including "misses again"; Progress page; Settings page.
- [x] 4.9 Installable web app (PWA): a manifest scoped to `/ore/`, a service worker, the ear icon in 192/512 + apple-touch-icon, and iOS meta tags, mirroring shadow's implementation and its `test_pwa_manifest.py` (operator addition during build).
- [x] 4.8 Audio: the WebAudio path with an HTMLAudio fallback, the error card (Retry/Skip), and the "tap to play" prompt.

## 5. Docs

- [x] 5.1 ADR row in `docs/07-decisions.md` (Øre, read-only corpus mount, catalogue at boot).
- [x] 5.2 Øre in `docs/02-services.md`, the root `CLAUDE.md` project table and `docs/README.md` projects.

## 6. Verification

- [x] 6.1 Every criterion in `acceptance.md`, observed in dev compose with claude-in-chrome. *(Independent tester, headless Chromium: 1–39 PASS after fix round 1, except 1 (root `up`) and 7 (backup run), NOT VERIFIABLE in dev, and the zone-switcher half of 2 (mjolnir-hub not running). All three go to OPERATOR-CHECKLIST.)*
