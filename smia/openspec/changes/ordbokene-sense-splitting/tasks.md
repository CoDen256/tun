# Tasks

## 1. Shared pieces

- [x] 1.1 `senses.py`: `;`-only splitter that respects `( )`/`[ ]`; `split_values` unchanged for lexin and kaikki (OS1)
- [x] 1.2 `senses.py`: opt-out of `merge_items` in `Groups`, merging stays the default (OS2)
- [x] 1.3 `_ordbokene.py`: expand any `id`-only placeholder through the concepts table, `el` still `/` (OS6)

## 2. ordbokene adapter (`/definitions` and `/expressions`)

- [x] 2.1 `;`-only splitting and no merging on both kinds (OS1, OS2)
- [x] 2.2 Drop parts starting with `jamfør` or `til forskjell fra` (OS3)
- [x] 2.3 Keep `… :` prefixes in the text, strip a colon with nothing after it, emit no `labels`; remove `_split_label` (OS4)
- [x] 2.4 Keep `brukt som <pos>` as text in its own article's PoS; remove re-homing, borrowing, `switch_pos` and `POS_SWITCH_RE` (OS5)
- [x] 2.5 Update the module docstrings that describe the old rules

## 3. Cache

- [x] 3.1 Alembic migration after `b4e7d1a95c23` deleting `lookup_cache` rows for provider `ordbokene`, kinds `definitions` and `expressions`

## 4. Tests

- [x] 4.1 Record fixtures for `plante`, `dyr` and `være`; add a test per new or changed scenario in both spec deltas
- [x] 4.2 Rewrite the ordbokene tests that assert the old split, labels or PoS re-homing (`test_ordbokene_definitions.py`, `test_dictionary_adapter_fixes.py`)
- [x] 4.3 Confirm the dict.cc, google, lexin and kaikki tests pass without edits
- [x] 4.4 Run the full smia test suite

## 5. Documentation

- [x] 5.1 Add the next free ADR row to `docs/07-decisions.md` and mark D173 as amended for ordbokene
- [x] 5.2 Live check on the dev stack: `en plante`, `stille`, `god`, `dyr`, and `/expressions` for `være`
