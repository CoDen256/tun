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
- **A `/definitions` candidate is one entry, PoS and gender, holding its
  definitions** **BREAKING**:
  `{entry, pos?, gender?, definitions: [{definition: {nb?, en?, de?}, complement?, labels?, examples?: [{nb, en?, de?}]}]}`.
  This replaces `definitions-split`'s `{entry, definition, pos, senses}`:
  - One candidate has the shape of a stabbur note.
  - Each item is one sense, with its explanation in the languages the
    source has and its own examples.
  - The `[labels] {article}` string becomes a scalar `gender` on the
    candidate plus a plain `labels` list on the item.
  - A new `complement` marks a sense that comes with a preposition, filled
    only where the source marks it (`stille opp (for)`).
- **New kind `POST /expressions`** returns the fixed expressions, idioms,
  related entries and compounds a dictionary prints for the word:
  `{expression, pos?, definitions?: [same item]}`.
  - Each expression is one candidate, because stabbur makes one note per
    expression.
  - `pos` is present only on related entries that have their own word
    class.
  - Ordering: PoS tier, then gender, then richness, then length.
- **`limit`** (optional, counting candidates) on both kinds.
- **Text is returned as the source writes it** on both kinds: no
  capitalisation and no added final dot. The `/examples` sentence normaliser
  goes with the kind.
- **`ordbokene`**:
  - On `/definitions`, every sense comes with its examples, homographs
    merge, and a "brukt som adverb" sub-sense lands in an `adverb`
    candidate.
  - On `/expressions`, every *fast uttrykk* on the word's own page is
    returned. A definition is no longer lost because it has no example.
- **`lexin`** (`nb` only; its English dictionary is not aligned):
  - On `/definitions`, entries are grouped with their examples, and
    `(om tid:)` and "brukes også som adverb" become labels.
  - On `/expressions`, related entries (`stille opp`, `framstille`),
    idioms (meaning in parentheses → definition) and compounds (`sms`) are
    returned.
- **`kaikki`** (`nb→en` only):
  - On `/definitions` it is a new provider: English glosses per sense,
    examples with kaikki's aligned English, usage tags as labels;
    `form-of` senses, quotations and full-text hits are gone.
  - On `/expressions` it returns the entry's `derived` list, filled from
    kaikki's own entries where they exist.
- **`lang` replaces `lang_from`/`lang_to`** on `/definitions` **BREAKING**,
  and `/expressions` takes it too: the source language (`nb` only for now).
  Every provider returns every target it holds: dict.cc `en`+`de`, google
  `nb` synonyms + `en` + `de` (two calls), kaikki `en`, ordbokene and lexin `nb`.
- **dict.cc** (both adapters) on `/expressions`:
  - its multi-word entries containing the word, written as dict.cc writes
    them
  - one item merging `en`+`de`
  - `audio: true` from the API when there is a human recording
- **`tatoeba` and `leipzig` are removed from smia, data included**
  (adapters, imports, the `corpus_sentence`/`corpus_collocation` tables).
  Without `/examples` neither has a role: tatoeba tags 18 Norwegian
  idioms in total, and leipzig's "expressions" are frequency pairs.
- **Try-it console:** a PoS hint dropdown, two-way synced with the JSON
  body (`mockups/smia-tryit-pos.html`); `examples` is dropped and
  `expressions` added.

## Capabilities

### New Capabilities
- `expressions-api`: `POST /expressions`, fixed expressions, idioms, related
  entries and compounds for the queried word, each with nested definitions
  (keyed by language) and examples.

### Modified Capabilities
- `definitions-api`: a candidate becomes one entry, PoS and gender holding a
  list of sense items (definition keyed by language, complement, labels,
  examples). ordbokene and lexin carry their examples.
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
