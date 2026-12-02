# ore-learning-path

## Why

Operator feedback (verbatim): "I want a way to organize the exercise learning in a predefined order, so that I don't have to pick some vowel at random but have a dedicated page, where it lists in which order which type of exercise of each pair I should do next. Ideally it should mix them … Match of y and i, then Match of consonant p/b, then in some amount of exercises it should return to Identify of y and i (only if Match was done correctly; if not, repeat Match until I get 1/3) … then come back to Match for 2/3 … alternating vowels with consonants, then tones … record and compare only after all exercises of that pair are 3/3."

And: "the list is always dependent on the current state of progression across all pairs/exercises, so I can do things separately"; "if I only follow the list, the order stays the same and never jumps — only if I do something out of order may it change unpredictably"; "10 steps is enough"; "computed per selected dialect on demand; in mixed mode it constructs its own line, each exercise run in mixed mode"; "a separate tab + a Next up banner".

## What Changes

- **A new Path tab** listing the next **10 steps** of a curriculum for the selected dialect (or for All dialects).
- **A step = (exercise, mode, level).** E.g. "Match · y: – i: · → 1/3". It is done when every word pair of that exercise that is recorded in the dialect has a best streak ≥ the level in that mode. A step runs as a lesson (one round, the pairs furthest behind first).
- **Next-up banner** (home): row 1 of the same list, with a Start button.
- **The list is a pure function of progress:** one fixed canonical order of all steps (per dialect), filtered to the steps not yet done. Nothing is stored. Completing the first step removes it and leaves steps 2–10 exactly as shown; a failed step stays at the head; work done out of order simply removes those steps from wherever they were.
- **Canonical order:** exercises are woven across types (vowels, consonants, word accent, stress, clusters, intonation) so steps alternate; within an exercise, Match → Identify → Write → (Tone), at level 1/3, then again at 2/3, then 3/3; a step's follow-up comes several steps later, never right after; Record & compare comes last, once the exercise is 3/3 in every counted mode.
- **Any row can be started** (skip around); starting never changes the list except by the progress it produces.
- **All dialects** has its own line: same canonical order over every exercise recorded anywhere, each step a mixed round; a step is done when all recorded dialects reach the level.

## Capabilities

### New Capabilities
- `ore-path`: the curriculum list, its determinism rule, and the banner.

### Modified Capabilities
(none)

## Impact

`ore/` only: a pure `path.py` (schedule from the cell map and catalogue), one read-only endpoint `GET /api/v1/path?dialect=`, lesson start with a pair filter, the Path tab and the banner in `ui/`. No schema change, no stored state.

**Depends on `ore-best-streak-and-cross-dialect`** (levels are best streaks). Land that first. A **UI mockup** (Path tab, banner, step rows) must be produced and agreed before building, per the batch workflow.
