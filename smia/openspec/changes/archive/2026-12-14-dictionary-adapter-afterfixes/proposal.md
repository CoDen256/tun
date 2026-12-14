# Proposal

Operator follow-ups (2026-12-14) to `dictionary-adapter-fixes`, given right
after it was archived. Same package (`smia dictionary adapter fixes`, batch
`stabbur-ui-review`), same smia-only scope.

## Why

The first pass got the shape right but left four rough edges: German case labels
(`Akk.`, `Dat.`, …) clutter every sense; a dict.cc expression still spells its
object slot inside the expression (`å ta opp noe`) instead of carrying it as a
complement; the gloss word cap still turns some real explanations into labels;
and the complement rule names the infinite class (adverbs to exclude) instead
of the closed one (prepositions to include).

## What Changes

- **AF1:** German labels made only of case markers are dropped.
- **AF2:** A dict.cc expression ending in a complement tail drops the tail from
  `expression` and carries it as the item's `complement`. `å ta opp noe` →
  `å ta opp` + `noe`; `å ta opp noe (med noen)` → `å ta opp` + `noe (med noen)`;
  `å ta igjen noe` → `å ta igjen` + `noe`; `å ta seg av noe` → `å ta seg` +
  `av noe`. A tail may end in one parenthesised group, on `/definitions` too.
- **AF3:** The gloss word cap is removed (surveyed: 146 bracket kinds, all
  explanations, move from label to definition).
- **AF4:** The complement rule detects **prepositions** from a closed list;
  anything else before the object is an adverb/particle and the term stays an
  expression. Replaces DA1's adverb-only-particle exclusion list.

## Capabilities

### New Capabilities
- none

### Modified Capabilities
- `definitions-api`: German case labels dropped; complement tail = preposition allowlist + optional parenthesised group; no gloss word cap.
- `expressions-api`: a trailing complement tail moves from `expression` to the item's `complement`.

## Impact

`smia/adapters/_dictcc_terms.py`, possibly `dictcc_api.py`/`dictcc_static.py`.
Cached dict.cc `/definitions`, `/expressions` (and `/tts` if its senses change)
answers are stale again: one more scoped cache purge. No stabbur change:
stabbur already stores and shows `complement`.
