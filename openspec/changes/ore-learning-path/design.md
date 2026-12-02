# Design — ore-learning-path

## Context
After `ore-best-streak-and-cross-dialect`, `mastery.cells()` gives each (exercise, item, mode, dialect) cell a best streak 0–3 that never drops. That is the whole state the path needs.

## Decisions
1. **Static canonical order, filtered by progress.** For a dialect D (or "all"), build the full ordered list of steps `(exercise, mode, level)` for exercises that have recordings in D. It depends only on the catalogue and D — never on progress. The shown list is the first 10 entries whose step is not done. Consequences, by construction:
   - doing step 1 removes it; steps 2–10 are unchanged and a new 10th appears;
   - a failed step is not done, so it stays at the head;
   - out-of-order work removes those steps from wherever they sat — the only way the list "jumps".
   The earlier idea of simulating forward is not needed.
2. **Steps and done-ness.** Step (e, m, t) is done when, over e's word pairs recorded in D, `min(best streak in mode m) ≥ t`. In All dialects: over every recorded dialect of every pair. Done never reverts (streaks never drop).
3. **Order within an exercise:** for t = 1, 2, 3: for m in counted modes in Match-first order (`MODE_ORDER`; Tone only for word accent / stress; Focus then Which question? for intonation). Then a final Record & compare step (not a streak: done when a record round for e exists in D; any dialect in All).
4. **Weaving (the spacing).** Within each type, exercises keep catalogue order. Group the j-th exercise of every type that still has one into **block j**. A block's steps are emitted **stage-major**: stage 1 (Match 1/3) for each exercise of the block in type rotation (v, c, wa, st, cl, in), then stage 2 (Identify 1/3) for each, and so on to Record. So: Match y/i, Match p/b, Match tone…, then Identify y/i — a gap of one block width (≈ number of types) — and Match 2/3 returns after a full level (3–4 stages) later. Blocks follow each other. Types with no recordings in D are skipped; a type with fewer exercises drops out of later blocks.
5. **Lesson.** Starting a step opens one round (the user's round length) of that exercise and mode, restricted to the word pairs still below the level, furthest behind first, repeating pairs if the round is longer than the lagging set; in All dialects it is a mixed round over the lagging (pair × dialect) cells. If one round does not finish the step, the step stays and the row shows `n / N pairs`.
6. **API.** `GET /api/v1/path?dialect=<name>|all` → `{steps: [{ex, mode, level, pairsDone, pairsTotal}], … }`, computed on request from the same cell map as progress. Round start gets an optional pair filter (`ex`, `mode`, `level`) — the builder may extend `GET /mixed-round` or add a sibling.
7. **Skipping.** Every row has a Start; the client does nothing special. Rows are not reorderable.

## Risks / Trade-offs
- **Huge exercises** (a 238-word word-accent set) make one step take many lessons; the progress count on the row makes that visible. Revisit if it drags.
- **Long first block:** the first block only advances at the speed of the slowest exercise in it; later blocks come only after block 1's whole 3-level run. Block size could be capped (tier 2).
- **Recompute cost:** one pass over the cell map per request, the same as progress. Fine for one user.
- **Record done-ness** ("a record round exists") is a simplification; a re-record requires the normal exercise page.

## Builder's judgment (tier 2)
Exact weaving of type rotation and any block-size cap; the endpoint shape; the lesson's pair choice when ties; all visuals follow the agreed mockup.
