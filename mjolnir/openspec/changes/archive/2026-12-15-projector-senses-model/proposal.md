## Why

stabbur's public read API changed shape under D172, D173 and D175. Meaning now
lives in `senses`, `lemma` became `headword`, a word note returns
`translations: []`, `examples` is gone, and word notes gained `variants`. The
Mjølnir builder still projects the old fields. Card building has been suspended
since D172, because a publish today would blank the E and X faces of every word
card. One word note shape (a verb with `inflections: {}`) also crashes the
projector outright.

This change is batch `stabbur-ui-review`, package `adjustment to new api`.
It was designed with the operator on 2026-12-15 against a mockup built in the
hub's real card-preview popup (`mockups/card-projections.html`).

## What Changes

- **Word N face**:
  - the transcription line in the old superscript-tone layout, with `¹`/`²`
    mapped the same way `'`/`"` always were
  - the note's `headword` as-is (it carries its own article or `å`)
  - the inflection lines as today, with the infinitive not repeated
  - adverbs gain a `komparativ superlativ` line
  - `{}` or absent inflections give the headword alone, with no crash
- **Word and expression E face**: one numbered line per sense, always numbered,
  even when there is only one sense.
  - All definition values of all languages are joined with ` / `.
  - A sense's complement is placed before its definition in gray italic, e.g.
    `2. (for noen) lie to someone`. Complements never appear on N.
  - Expression notes add their `translations` as one unnumbered line at the end.
- **Word and expression X face**:
  - one paragraph per sense that has examples, numbered to match E, with
    Norwegian sentences only and no example translations
  - then, for verbs, a participle table
  - then, for word notes with `variants`, an alternative-spellings table
  - both tables are built from the stock `flex` row and `width` cell classes,
    because the device renders no `<table>`
  - `unsorted_examples` are not projected
- **Listening, pronunciation and grammar**: unchanged except that the new `¹`/`²`
  tone characters map to the same superscript as before.
- A word or expression note with no senses is still minted, with an empty or
  translations-only E. It is not held back.
- The run log's `examples` line, which now warns on every note, reports sense
  coverage instead.
- **BREAKING (content)**: the first publish after deploy regenerates every
  already-minted word and expression card in place, so the forecast shows
  nearly all of them as changed. Slot ids, decks and occurrences are untouched.
  This is expected, not a regression.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `builder-pipeline`: the note-to-card projection requirements for E and X are
  replaced, and requirements for the word N face, transcription tones, the
  participle and variant tables, and the run-log sense coverage line are added.

## Impact

- `mjolnir/builder/src/projector.js`: rewritten for the word and expression
  types, plus the transcription helper.
- `mjolnir/builder/src/pipeline.js`: the run-log coverage line only.
- `mjolnir/builder/test/`: projector and pipeline fixtures move to the new note
  shape.
- No device-plane change (docs/11). The card HTML stays within the tags and
  classes the stock bundle already renders.
- stabbur, smia and hub are not touched.
- Depends on stabbur `notes-additional-features` (NA5 `variants`), which builds
  first.
- After deploy, the operator re-enables card building, which has been
  suspended since D172.
