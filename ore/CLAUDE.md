# CLAUDE.md — ore/ (Øre)

Øre ("ear") is the CALST listening and pronunciation trainer. Read the root
`CLAUDE.md` first; the ecosystem standards (D151/D152) apply here unchanged.
The decision record is **D170** in `docs/07-decisions.md`; the change that
built it is `openspec/changes/ore-calst-clone/`.

## The rules that matter here

- **The UI is the accepted mockup, 1-1.**
  `openspec/changes/ore-calst-clone/mockups/ore-mockup.html` is the visual
  contract (operator: "exactly like this and not any different").
  `ui/app.css` and `ui/app.js` ARE that mockup's stylesheet and script; only
  the data layer differs (API calls instead of embedded data). Do not
  restyle, add copy, or "improve" anything visible. Every deviation the spec
  forced is marked in the code with the requirement it serves.
- **The corpus is smia's and read-only.** `../smia/providers/calst` and
  `../smia/providers/pygmalion/audio` are mounted `:ro`. Never write, copy or
  re-download them; smia owns the crawl. Øre never calls `smia-backend`.
- **The catalogue is derived, not stored** (`catalogue.py`): rebuilt at every
  boot in a background thread. Only results (`ore_answers`), settings
  (`ore_settings`, one row) and pair resets (`ore_pair_resets`, since
  ore-progress-per-dialect) are in the `ore` database.
- **Serve before migrate (D157).** `/_health` is 200 only when the catalogue
  is built AND the schema is ready. With the database down, drills still play
  (catalogue, takes and audio are file-backed and unguarded) and the page says
  results are not being saved.
- **Device plane:** nothing here touches it.

## Files

| file | what |
|---|---|
| `catalogue.py` | the derivation: scope, stable ids, the 13-record collapse (asserted), pair heuristic, tone classes, take index, LAC groups |
| `pairs_override.json` | hand-kept pair fixes; final say over the heuristic. Restart to apply |
| `intonation_words.json` | image name → stressed word for the intonation takes |
| `progress.py` | every derived view (accuracy, trend, weak pairs, confusion, By type, history) |
| `mastery.py` | progress per dialect: cells (item × mode × dialect, value = best streak ≤ 3, done = 3), roll-ups with N/A, mixed-round selection (ore-progress-per-dialect) |
| `path.py` | the learning path: fixed per-dialect step order, filtered by progress; pure, cached per catalogue (ore-learning-path) |
| `app.py` | routes; `scripts/bootstrap.py` is the entrypoint |
| `ui/` | `index.html`, `app.css`, `app.js`, `sw.js` (pass-through service worker) |
| `icons/` | PWA PNGs rendered from `libs/icons/ore.svg` by `scripts/render_icons.js` |

## Running

    cd ore && docker compose --env-file ../.env up -d --build   # 127.0.0.1:5058
    # root: docker compose up -d  → /ore/ through the gateway, no host port

Tests (catalogue facts against the real corpus; results API on SQLite):

    docker run --rm -v "$PWD/..":/repo:ro -e PYTHONPATH=/repo/libs -e INTERNAL_TOKEN=test \
      -w /repo/ore <the ore-backend image> sh -c 'pip install -q pytest; python -m pytest -q -p no:cacheprovider'
