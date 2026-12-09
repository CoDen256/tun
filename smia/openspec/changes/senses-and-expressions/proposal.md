# Proposal — senses-and-expressions

*Package "smia afterfixes /examples" of batch `shadow-smia-pronunciation`,
designed with the operator 2026-12-09. smia only: the stabbur and
hover-translate amendments this forces are owed, recorded in the batch's
`OPERATOR-CHECKLIST.md`, and not made here.*

## Why

A note in stabbur is a headword with a part of speech, a gender, inflections,
IPA and audio, and then its **meanings**. Every dictionary source smia reads
is already built that way: headword → PoS → sense → definition + the examples
that illustrate exactly that sense. smia cuts that tree in two. `/definitions`
returns the definitions with no examples, and `/examples` returns examples
with a `sense` string beside them. stabbur then stores two unrelated flat
lists, so which example illustrates which meaning is lost.

`/examples` also mixes four unrelated things in one list: lexicographers'
usage examples, fixed expressions, literary quotations and free-text corpus
sentences. The corpus hits are where wrong senses come from. kaikki's
full-text search returns `Kunden har alltid rett` for `rett`, with the sense
"a customer" taken from the entry it happens to be filed under. Fixed
expressions are not uses of the word at all. They are neighbouring notes the
operator may want to create, and have nothing to do with the note's own
meanings.

## What Changes

- **`/examples` is removed as a kind**, for every provider. **BREAKING.**
  - Usage examples move into the sense they illustrate, on `/definitions`.
  - Fixed expressions move to the new `/expressions` kind.
  - Quotations and free-text or corpus occurrences are dropped.
- **A `/definitions` candidate is one sense** **BREAKING**:
  `{entry, pos, gender?, labels?, definitions: {nb?, en?, de?}, examples?: [{nb, en?, de?}]}`.
  This replaces `definitions-split`'s `{entry, definition, pos, senses}`:
  - `definition` becomes a language-keyed `definitions` object, so one
    meaning can carry its explanation in several languages.
  - The `[labels] {article}` string becomes two fields: a scalar `gender` and
    a plain `labels` list.
  - The examples belong to their sense.
- **New kind `POST /expressions`** returns the fixed expressions a dictionary
  prints under the queried word:
  `{expression, pos?, meanings: [{definitions?, examples?}]}`. Each
  expression is one candidate, with its meanings nested inside it, because
  stabbur makes one note per expression.
- **Text is returned as the source writes it** on both kinds: no
  capitalisation and no added final dot. The `/examples` sentence normaliser
  goes with the kind.
- **`ordbokene`** is rebuilt on both kinds:
  - On `/definitions`, every sense comes with its examples. A "brukt som
    adverb" sub-sense becomes its own `adverb` sense.
  - On `/expressions`, every *fast uttrykk* in the word's own articles is
    returned, with one meaning per definition. A definition is no longer
    lost because it has no example.
- **Pending in this design session** (filled into this change as the operator
  settles each one): `lexin`, `kaikki`, `tatoeba`, `leipzig` and `dict.cc`,
  covering what each contributes to `/definitions` and `/expressions`, and
  whether `tatoeba` and `leipzig` survive at all. Also the try-it page's
  `pos` dropdown.

## Capabilities

### New Capabilities
- `expressions-api`: `POST /expressions`, fixed expressions containing the
  queried word, each with nested meanings (definitions keyed by language plus
  examples).

### Modified Capabilities
- `definitions-api`: a candidate becomes one sense, with `definitions` keyed
  by language, its own `examples`, and `gender` and `labels` as separate
  fields. ordbokene's senses carry their examples.
- `examples-api`: removed entirely.
- `smia-ui`: the try-it console drops `examples` and offers `expressions`.
- `provider-catalog`: `GET /providers` lists `expressions` and no longer
  lists `examples`.

## Impact

- **smia**:
  - `registry.py` kinds, `app.py` routes, `example_text.py` (deleted)
  - `adapters/*_examples.py`, `adapters/_examples.py`
  - `adapters/ordbokene_definitions.py`, `adapters/_ordbokene.py`
  - `adapters/_dictcc_terms.py` (field shape) and every `/definitions`
    adapter (field shape)
  - the try-it UI, tests
- **Amends unarchived changes.** `definitions-split` DF3 and its senses
  notation, `ordbokene-definitions`, and `smia-provider-unification`'s
  examples-api delta are all amended. This change must build after them and
  archive after them (same spec-sync hazard as `/ipa` and `/tts`).
- **Owed, not done here** (operator: smia only):
  - stabbur's note model (`translations` + `examples` → senses, plus an
    Expressions source for new notes) and its Examples field. That field
    calls `/examples` and errors once smia ships without the kind.
  - The queued `stabbur-examples-types` was written against `/examples` and
    must be redesigned, not amended.
  - hover-translate, if it reads `/definitions`' `definition` field.
  - Mjølnir's card fields that read a note's translation and context.
- **Device plane**: untouched.
