# Proposal — sense-synonym-lists

Batch `stabbur-ui-review`, package `stabbur senses & expressions editor
rehaul`, smia half of stabbur `senses-editor-rehaul`. The two deploy
together.

## Why

A sense item's `definition[lang]` is one string, and synonyms are packed into
it three different ways:
- smia's own `merge_items` joins with `/`, and google's adapter with ` / `;
- ordbokene, lexin and kaikki print `,` and `;` lists.

stabbur now edits each synonym as a pill (operator, 2026-12-14, "stabbur and
smia should support it"). It needs them separate, and splitting `/` after the
fact breaks dict.cc's own `jdn./etw.` and `sb./sth.`.

Separately, kaikki's `/expressions` returns English glosses and stray words
as expressions. On `falle`, 12 of its 29 rows are `ramshackle`,
`be discontinued`, `break down`, `noen` and the like.

## What Changes

- **SY1** `definition[lang]` becomes a non-empty list of strings on
  `/definitions` and `/expressions`, for every provider (D173).
- **SY2** Items sharing a value still merge, but their values are unioned
  into the list, never joined.
- **SY3** The split is per provider, as previewed to the operator on live
  data:
  - ordbokene, lexin and kaikki split on top-level `,` and `;`, never inside
    `( )` or `[ ]`;
  - dict.cc and google never split. They emit the list they already hold
    instead of joining it.
- **SY4** A kaikki `/expressions` candidate must contain the headword (or an
  inflected form). Text after ` = ` is dropped.

## Capabilities

### Modified Capabilities
- `definitions-api`: item `definition` values are lists, union merge,
  per-provider split.
- `expressions-api`: inherits the item shape, and kaikki's candidate filter.

## Impact

`smia/senses.py` (`merge_items`), `adapters/google_translate.py`,
`ordbokene_definitions.py`, `lexin_definitions.py`, `kaikki_definitions.py`,
kaikki expressions. Every cached `/definitions` and `/expressions` answer is
stale and must be purged on deploy. The only consumer is stabbur (the
hover-translate extension calls only `/translations`, D143).
