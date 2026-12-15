## Context

The builder pulls ready notes from stabbur `GET /api/notes` and projects each
one into `{N, E, X, A}` HTML (`builder/src/projector.js`). The phone renders
that HTML with the stock app's own renderer, which hub emulates in
`hub/src/cardRenderer.js`:
- **tags:** only `div`, `p`, `b`, `i`, `span`, `br` and `a`. There is no
  `<table>`.
- **classes:** only the stock set, among them `center`, `left`, `flex` (a
  row), `width` (a 100-unit cell), `sup`, `supWrap`, `italic`, `darkBlue`
  and `royalRed`.

stabbur's note shape since D172, D173 and D175:

- `headword`: carries its own article or `å`
- `inflections`: the smia slot names
- `variants`: `[{headword, inflections}]`
- `senses`: `[{definition: {nb?: [str], en?: [str], de?: [str]}, complement?, examples: [{nb, en?, de?}]}]`
- `unsorted_examples`
- `translations`: served for expression, listening, pronunciation and grammar
  only, `[]` on a word note
- `transcription`: tones as `¹`/`²` after the D174 / NA2 normalization;
  legacy rows may still carry `'`/`"` and `/…/` or `[…]`

Every decision below is the operator's (design session, 2026-12-15). The
accepted mockup is `mockups/card-projections.html`. The script that renders it
with the real hub popup is next to it (`mockups/build.mjs`,
`mockups/projectorAfter.js`, `mockups/notes.js`). Its `projectorAfter.js` with
default options is the reference output: the decided defaults are o1 = A
(always numbered), o2 = A (no example translations), o3 = A (unsorted
examples dropped), o4 = A (flex tables), and comp = C2 (gray italic).

## Goals / Non-Goals

**Goals:** project the new note shape faithfully, as decided below, and never
crash on a valid stabbur note.

**Non-Goals:** the `adjustment to new api v2` items (the daily no-op build,
`probeDurationMs`, the OTA pull cursor, volume normalisation, hover-translate).
The `{}` inflections crash is fixed here only as a side effect of the rewrite.
Any change to stabbur, smia, hub or the device plane is also out of scope.

## Decisions

### PS1: the transcription keeps the old superscript layout
- Strip any leading or trailing `/`, `[`, `]` and whitespace.
- Map each of `¹` and `'` to `<div class="sup">1</div>`, and each of `²` and
  `"` to `<div class="sup">2</div>`.
- Render `[&ensp;<ipa> ]`.
- On word N, the line is `<div class="supWrap">…</div>` followed by `<br>`,
  exactly the current wrapper. Listening and pronunciation keep their
  `lg arialFont supWrap` wrapper.
- No transcription means no line. The current rule (no empty wrapper) holds.

The operator rejected plain `[ ²lyːvə ]`: in Poppins, `¹` reads as an
apostrophe.

### PS2: the word N face
`<div class="center">`, then these lines joined by `<br>`:
1. the transcription (PS1)
2. the headword: `headword` if it is non-empty after trimming, else `text`.
   It is used verbatim, never rebuilt from `article` plus text, never
   prefixed with `å`/`har` (smia already carries them).
3. the form lines, by part of speech:
   - substantiv: `sg_def`, `pl_indef`, `pl_def`, one per line
   - adjektiv: `nøytrum flertall`, then `komparativ superlativ`
   - verb: `presens`, `preteritum`, `perfektum`, one per line; never
     `infinitiv`, because the headword already is the infinitive
   - adverb: `komparativ superlativ`
   - every other part of speech: none

An absent slot is skipped, and a group with no present slot gives no line.
`{}` or null inflections give the headword alone. A slot value is shown as
stored, including `/` spelling variants such as `kastet/kasta`. Complements
never appear on N.

### PS3: the E face of word and expression notes
`<div class="center">`, then one line per sense in stored order, joined by
`<br>`.
- Each line is the sense number and a period (`1. `), always, even when there
  is only one sense.
- If the sense has a complement, it comes next as
  `<span class="italic darkBlue">(<complement without its outer parentheses>)</span> `.
- Then every non-empty definition value: all languages, in the order `nb`,
  `en`, `de`, then any other language alphabetically; values in stored order,
  joined with ` / `, with no language marker.
  *(CORRECTED 2026-12-15, build session — this said "the sense's stored
  language-key order". stabbur stores `definition` as JSONB, which returns
  two-letter keys alphabetically regardless of insertion order, so there is
  no stored order to follow and `de` led every mixed-language line. The
  mockup was rendered from a JS object literal and so showed English first;
  the explicit order is what reproduces the accepted rendering.)*
- A sense with no definition values shows `—`, so the numbering stays aligned
  with X.

An expression note then adds one unnumbered line: its `translations` texts
joined with ` / `, omitted when there are none. Zero lines in total gives an
empty E (`""`). The note is still minted.

### PS4: the X face of word and expression notes
`<div class="left">`, then these paragraphs in order. If there are none, X is
`""`.
1. For each sense with at least one example, one `<p>`: that sense's number
   (the same as on E), then each example's `nb` text, the sentences joined by
   `<br>`. Example translations are not shown. Senses without examples are
   skipped, and the numbers of the others do not shift.
2. Word notes with `pos = verb` whose inflections hold at least one participle
   slot: one `<p>` holding one `<div class="flex">` row per present slot, in
   the order `presens_partisipp`, `perfektum_partisipp`,
   `perfektum_partisipp_nøytrum`, `perfektum_partisipp_flertall`. Each row has
   two cells:
   - `<div class="width darkBlue">` holding the label: `pres. part.`,
     `perf. part.`, `perf. part. n.` or `perf. part. pl.`
   - `<div class="width">` holding the form
3. Word notes with a non-empty `variants`: one `<p>` holding one
   `<div class="flex">` row per variant. The row's cells are each a
   `<div class="width">`: the variant's headword, then that variant's PS2 form
   lines, using the note's `pos`.

`unsorted_examples` are never projected.

### PS5: other note types
Listening, pronunciation and grammar are byte-identical to the current
projector, except that PS1 now also maps `¹`/`²`. Their E keeps the
per-language translation grouping that already exists.

### PS6: the run log
The pipeline's examples-coverage line becomes a senses-coverage line,
`senses: <k> of <n> eligible notes carry senses`. It is no longer a warning,
and there is no `examples` field check.

## Risks / Trade-offs

- **The phone may clip the variant table.** A row of 4 `width` cells needs
  400 units against a 308-unit text width. The browser preview squeezes and
  wraps the cells (`har loge/har løyet` becomes 3 lines), but React Native does
  not shrink fixed-width children, so the phone may clip the last cell instead.
  The operator chose the table anyway. Checking it on the device is a live
  item in the batch checklist. If it clips, the fix comes back through the
  backlog.
- **The first publish regenerates every card.** It rewrites the content of
  every minted word and expression card (D-C2 regeneration). That is intended,
  and it does not touch slots, decks or occurrences.
- **A note with many senses overflows E.** `på` with 6 long senses scrolls on E
  (E and X scroll; N does not). That is accepted.
