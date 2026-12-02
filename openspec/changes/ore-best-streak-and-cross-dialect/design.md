# Design — ore-best-streak-and-cross-dialect

## Context
`mastery.cells()` already returns, per (exercise, item, mode, dialect), the correct flags since the item's latest active reset. Today `is_done` looks at the last 3 flags. Nothing is stored, so changing the rule re-reads all history.

## Decisions
1. **Best streak = longest run of consecutive correct flags**, capped at `DONE_RUN` (3). `done` = best ≥ 3. Pure change of `streak()` / `is_done()` in `mastery.py`, and the same two functions in the UI.
2. **`Rollup.pair_x`** = mean over the counted modes of `best / 3` (was done/modes). Levels above `pair_x` are unchanged. `pct()` keeps its "100 only when everything is done" clamp; so a pair at 3/3 in every mode is 100, and anything less is at most 99.
3. **Reset** still works by cutting answers at the reset time, so a reset zeroes best; undo restores it. No change to `pair_resets`.
4. **Equal credit in the exercise-level `ex.acc`/ring**: unchanged (accuracy is a different number).
5. **Cross-dialect trials.** Only **Match** (AXB) has reference audio besides the target, so only Match gets cross pairs: X's take comes from the cell's dialect, A and B from a different dialect that has both words recorded. Identify, Write and Tone play one audio, so they are unchanged. Intonation (Focus) is Oslo-only and unchanged.
6. **Round building.** The round is the unfinished (pair × target dialect) cells as today; a random ~⅓ of the Match items get a reference dialect different from the target's (sampled from dialects that have both words). Never the full product.
7. **Attribution.** The answer still carries `played_dialect` = the target's dialect, so cells attribute exactly as today. A new nullable column `ref_dialect` stores the reference dialect for analysis. It never affects cells.
8. **Phone result line.** `.sum-hero` single column becomes `minmax(0, 1fr)`; `.sum-bar` gets `min-width: 0`, `.sum-bar i { min-width: 0 }`, and the numbers hide above 20 boxes (a container query or a `data-n` class set by `summary()`).

## Risks / Trade-offs
- **Credit with no decay:** one lucky streak counts forever. Intended (the operator's rule); the weak-pairs view still shows current accuracy.
- **A done cell can never un-done:** mixed rounds treat done cells as finished, so a pair you once got 3/3 is no longer drawn into mixed rounds. Reset is the way to practise it again.
- **Voice cue** in cross pairs is accepted by the operator.
- Whether the engine's AXB currently already draws A/B from random dialects in mixed mode must be read before building (`takeFor` in `ui/app.js`, mixed branch) — task 3.1.

## Migration Plan
One Alembic migration: `ore_answers.ref_dialect` nullable text. Applied by the serve-before-migrate boot. Rollback: the column is harmless.
