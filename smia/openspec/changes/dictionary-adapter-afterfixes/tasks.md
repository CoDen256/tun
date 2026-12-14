# Tasks

## 1. Rules

- [x] 1.1 AF4: replace the adverb-only exclusion with a closed preposition allowlist in complement detection, and accept an optional trailing parenthesised group; verify by tests: `ta opp` definitions give `noe` and `noe (med noen)`; `stille` gives no `opp…` complement; `banne` still `over noen/noe`
- [x] 1.2 AF2: strip a trailing complement tail from dict.cc expression terms into the item's `complement`, grouping by stripped expression; verify by tests on `ta` (`å ta opp` two items, `å ta igjen` `noe`, `å ta seg` `av noe`, no `å ta opp noe` candidate) and `stille` (`å stille noe til rådighet` unchanged)
- [x] 1.3 AF1: drop case-marker-only labels on every dict.cc kind; verify by tests (`Akk.`, `+Dat.`, `Gen., ugs. auch Dat.` dropped; `in einer Schlange` kept)
- [x] 1.4 AF3: remove the gloss word cap; verify by a test with a long Norwegian explanation bracket

## 2. Cache and verification

- [x] 2.1 Scoped cache purge migration for the affected dict.cc rows; verify alembic head after rebuild
- [x] 2.2 Run the smia suite (no new failures beyond the 9 pre-existing `/ipa`/NST ones) and check `acceptance.md` against the rebuilt dev adapters
