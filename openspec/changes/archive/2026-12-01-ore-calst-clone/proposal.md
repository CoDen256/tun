# ore-calst-clone

## Why

CALST (NTNU's listening and pronunciation tutor) has the best Norwegian minimal-pair, word-accent and intonation material available, but its UI is slow and hard to navigate. `calst-full-coverage` already crawled the whole corpus: every exercise, all 8 dialects, and about 54k recordings now sit in smia's git tree. The operator wants their own trainer on that data: CALST's exercises with a modern, minimal UI and navigation built from the sounds themselves.

Batch `shadow-smia-pronunciation`, package *CALST clone*, items (verbatim):
- "[idea] copy calst exercises, just better ui, navigation, every manifest is there. A new completly project, a clone of existing pygmalion/calst, using their data but with our ui for us."
- "[idea] use caslt/pygmalion data and create our own platform of sound training, or at least make an easy to navigate index to the calst excercises" (moved here from the Pronunciation package during design)

## What Changes

- **A new project, Øre** (technical id `ore`): directory `ore/`, service `ore-backend`, URL prefix `/ore/`, database `ore`. It follows the service standard (D151/D152): its own `compose.yaml` included by the root, standalone-runnable, serve-before-migrate (D157), and a health check.
- **The corpus is read, not copied.** `smia/providers/calst/` and `smia/providers/pygmalion/audio/` are bind-mounted read-only into `ore-backend`. Øre has no runtime dependency on `smia-backend`, and smia keeps owning the crawl.
- **Scope is sounds only:** sound contrasts, sound clusters, word accent (tonelag), stress and intonation. The 42 vocabulary exercises are out.
- **Home is a sound map:**
  - an IPA vowel chart and a consonant chart, each sound tinted by accuracy and opening a drawer of its contrasts;
  - four tiles: word accent, stress, intonation and clusters;
  - ⌘K search.
- **Drill modes:**
  - **Identify:** hear a word, pick it from its pair or from the whole set.
  - **Match** (AXB): A, then B, then X; answer with a word.
  - **Write it:** type the word you hear.
  - **Tone sketch:** pick the word's contour.
  - **Record & compare:** record yourself, compare with the reference, grade yourself miss / close / match.
  - **Focus** and **Which question?** for intonation.

  After every answer in a word-accent or stress drill, the contour sketches of the words involved are shown.
- **Dialects:** one global dialect (default Oslo) plus a "mixed speakers" switch.
- **Results are stored server-side** in the `ore` database: per-exercise accuracy, weak contrasts, confusion grid, history, and the "By type" progress breakdown.
- **A sixth database and role** in the shared cluster (`postgres/init/bootstrap.sh` `DATABASES`), and `ore` joins the backup dump set.
- **The gateway gains the `/ore/` operator zone:** `basic_auth` like every other zone, a status-page entry, and the `libs/icons/ore.svg` tab icon (D169).
- **smia (companion change `smia/openspec/changes/calst-intonation-trials`):** the crawler additionally fetches type `LAC` for the intonation exercise (948), which carries the question → answer → correct-focus trials that the `LAS` pool lacks.
- The UI is fixed by `mockups/ore-mockup.html` and must be implemented 1-1.

## Capabilities

### New Capabilities
- `ore-corpus`: how Øre derives its exercise catalogue from the read-only CALST corpus: scope, stable ids, pair reconstruction, contour patterns, intonation trials, dialects and voices.
- `ore-trainer`: the operator-facing trainer: the sound-map home, exercise pages, the drill modes and their after-answer feedback, settings.
- `ore-progress`: stored results and what is derived from them: accuracy, weak contrasts, confusion, history, self-graded pronunciation.

### Modified Capabilities
(none at the root level. The gateway zone, database and backup entries follow the existing `operator-auth`, `shared-database`, `service-standard` and `git-backup` requirements unchanged: Øre is one more instance of them, not a change to them. The crawler requirement change lives in the companion smia change.)

## Impact

- New: `ore/` (backend, UI, alembic, tests, compose, override), `libs/icons/ore.svg`.
- Changed:
  - root `compose.yaml` (`include: ./ore/compose.yaml`);
  - `postgres/init/bootstrap.sh` (`DATABASES` gains `ore`);
  - `grind/caddy/Caddyfile` (the `/ore/*` zone);
  - `grind/caddy/status/index.html` (status entry);
  - the backup service's dump list;
  - `docs/02-services.md` and `docs/07-decisions.md` (a new ADR row for Øre);
  - root `CLAUDE.md` project table.
- smia: `scripts/crawl_calst.py`, plus a new committed `providers/calst/calst_intonation.json` (companion change).
- **Device plane untouched** (docs/11). Mjølnir, stabbur and shadow are untouched.
- **Ordering:** the smia companion change lands before Øre's intonation work; everything else in Øre is independent of it.
