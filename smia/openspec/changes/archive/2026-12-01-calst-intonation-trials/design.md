# calst-intonation-trials — design

## Context
Probe of 2026-11-30 (design session of `ore-calst-clone`): `GET /Exercise/no/948?wrid=123` offers types `LAC` and `LAS` only. `POST /Exercises/Details {ExerciseId:948, wrid:123, vwrid:0, Type:LAC}` returns `Calst.IntonationExerciseData = shuffle([...])`, a JS literal with unquoted keys. Five samples per dialect added no trial after the first: 28 trials, the full set. *(Corrected during build, 2026-12-01: 28 distinct QUESTIONS; CALST serves 30 trials — 25, 26 and 27 share "Anne drar om et kvarter." with three different CAnswers — and the crawler now keys by trialNumber and keeps all 30.)* Non-Oslo dialects return identical trials with `sounds: []`. `focusWord` is always 0.

## Decisions
1. **A separate output file**, not a new key in `calst_manifest.json`: the main manifest's shape is consumed by extraction and import and stays untouched; Øre reads both.
2. **Store CALST's trial objects verbatim** (no grouping, no focus-word derivation, no clean-up). Grouping and image→word mapping are Øre's concern; the crawl's contract is fidelity.
3. **The same saturation rule**, keyed by question (wordID, or text when 0), so a future server-side change in draw size is handled.
4. Parsing the JS literal (quoting unquoted keys, or a tolerant parser) is the builder's choice (tier 2).

## Non-Goals
No new audio, no pygmalion import change, no other exercise's LAC/AXB/MP types.
