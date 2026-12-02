# Design — ore-progress-per-dialect

## Context
Every answer row already stores `exercise_id`, `mode`, `pair`, `played_dialect` and `correct` (ore-calst-clone), so per-dialect progress can be computed from existing data with no backfill. Recordings are very uneven across dialects (measured 2026-12-01):
- 2,528 contrast words have takes in only 1 dialect, 1,509 in all 8;
- clusters, stress and intonation are Oslo-only;
- 754 word-accent words have takes in all 8 dialects, 222 only in 1.

"Has recordings" is therefore per pair and dialect: both words of a pair (or every take of an intonation group) have a local take in that dialect.

## Decisions
1. **Cell state is computed from the answers table on request**, as all of Øre's progress views are (ore-calst-clone design §7). A cell = (exercise, pair key, mode, dialect). Done = the last 3 answers after the pair's reset are all correct. No counters are stored; nothing to migrate.
2. **Pair identity** = the exercise id plus the sorted pair words. For intonation, the group id stands in as the pair key, with Focus and Which question? as its modes. Answers saved before this change with `pair: null` (Focus / Which question?) map to their group through the exercise and target.
3. **Reset = a new table `pair_resets(exercise_id, pair_key, at, undone_at)`.** Progress ignores answers before the latest non-undone reset. Undo sets `undone_at`. Answers are never deleted.
4. **Roll-up exactly as in the spec.** Averages are unweighted means of pair %, so each pair weighs equally whatever its number of modes. A sound's pair set comes from the existing sound index (every contrast exercise maps to its two sounds), unioned across exercises, positions and lessons. *(Corrected during build: pairs count per exercise; identical words in two exercises are two pairs, because cells are per exercise.)*
5. **Mixed-round selection:**
   - list the (pair, dialect) cells of the chosen exercise and mode that are not done and have recordings;
   - shuffle them, spreading dialects so no dialect repeats back to back where possible;
   - take up to 3× the round length;
   - the played take comes from that cell's dialect, and the answer records it.
6. **Dialect switcher state** is the existing server-side settings (`dialect`, `mixed`). The top-bar menu writes the same settings, so there is no new store.
7. **Match-first:** a single ordered mode list in the UI drives cards, cells, detail and keys.
8. **API:** progress responses gain `?dialect=<name>|all`, with per-sound and per-exercise % and cell maps for one exercise. New endpoints POST a reset and POST an undo for a pair. Exact shapes are the builder's call (tier 2).

## Risks / Trade-offs
- **Computing on every request scans all answers.** Fine for a single user at thousands of rows. → An index on (exercise_id, mode, played_dialect, at). Caching is only added if measured slow.
- **Old answers made under "mixed" already carry their played dialect,** so they attribute correctly.

## Migration Plan
One Alembic migration (`pair_resets` plus the index), applied by Øre's own serve-before-migrate on boot. No data change. Rollback: the table is harmless if left.

## Builder's judgment (tier 2)
API shapes; how mixed rounds spread dialects; the undo toast duration (the mockup shows 7 s); the long-press timing. Everything visible is fixed by `mockups/ore-progress-mockup.html`.
