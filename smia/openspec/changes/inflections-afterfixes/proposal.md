## Why

`smia-provider-unification` (IF1–IF9) unified `/inflections`. Its own operator
review (batch `shadow-smia-pronunciation`, package *smia afterfixes
/inflections*, 2026-12-07) found what the response shape still gets wrong
**before** stabbur builds on it:

- perfektum lacks `har`, and particle verbs get invented participles
  (`tatt opp`, `seende opp`, `gledende seg`);
- `pos` is a one-element list and `gender` repeats `paradigm.article`.
  An `/inflections` candidate is by definition one lemma × PoS × gender
  class, so both are noise;
- `lemma` is not a citation form (`kaste` instead of `å kaste`), and
  `detected` mixes what smia read in the text with what it guessed from the
  candidates;
- paradigm keys arrive alphabetically (`article, pl_def, pl_indef, …`): Flask
  sorts keys, and the JSONB cache doesn't keep key order;
- `stille` returns two byte-identical adjectives (ordbank homographs that differ
  only by `lemma_id`).

stabbur's `stabbur-inflections` hasn't been built, so the contract can still change
cheaply.

## What Changes

- **BREAKING** candidate `lemma` → `headword`; a verb's headword always starts with `å`
  (`å ta opp`).
- **BREAKING** an `/inflections` candidate's `pos` is a **scalar** (`"verb"`), and
  `/inflections` candidates carry **no `gender`**. These are named exceptions to
  `candidate-contract`; every other kind keeps its lists.
- **BREAKING** `detected` reports only what the text says:
  `{pos?, lemma, article?, particle?, complement?}`. `lemma` is the bare word, and
  nothing falls back to the first candidate.
- Query reading (shared `parse_query`, so every kind): the parenthesised part is the
  `complement`. Everything after the bare word, outside parentheses, is the
  `particle`, and a multi-word query is a verb + particle with or without `å`.
  `TRAILING_PARTICLES` is retired from the parser. A leading `en/ei` is accepted as an
  article.
- Paradigm content: `perfektum` always starts with `har`, and `infinitiv` always with `å`.
  When smia carries a particle itself, the four participle slots are omitted.
- Verb slot order: `presens_partisipp` moves before `perfektum_partisipp`.
  Every paradigm is emitted in canonical slot order, so key order is a
  guarantee.
- Identical candidates (the same headword, pos and paradigm) collapse into one,
  and homographs whose forms differ stay apart.

## Capabilities

### Modified Capabilities
- `inflect-api`: response shape, detected, paradigm content, slot order, collapse.
- `candidate-contract`: `/inflections` exceptions to the list-shaped `pos` and to `gender`.
- `norwegian-input`: one query reading (article / å / particle / complement) for every kind.

## Impact

- smia: `norwegian.py` (`parse_query`), `adapters/_paradigms.py`, `adapters/ordbank.py`,
  `adapters/kaikki.py`, `ordering.py` (`order_inflections_payload`), `routes/generic.py`
  (key sorting), `/inflections` cache rows (invalidated once more), `smia/CLAUDE.md`'s
  "a candidate reports gender as a list" line, and `docs/06-smia.md`'s `/inflections` shape.
- **stabbur:** the queued, unbuilt `stabbur-inflections` (package *smia provider
  data…*) was written against the old shape: `lemma`, the `pos` list, `detected.lemma`
  with the article, and the old verb order. **It must be amended to this contract
  before it builds**, and it builds after this change. That amendment belongs to its
  own package (operator, 2026-12-07: "smia only").
- Mjølnir: none. `projector.js` uses `ensurePrefix("å ", …)` and `ensurePrefix("har ", …)`,
  which are idempotent.
- hover-translate: none. It doesn't call `/inflections`.
- Builds after `smia-provider-unification` + `provider-contract-unify` (it amends them).
