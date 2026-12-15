## REMOVED Requirements

### Requirement: A note's examples become the X face, one per line
**Reason**: stabbur no longer serves `examples` (D172). Examples live inside
senses, and the X face is now built from them.
**Migration**: replaced by "The X face of word and expression notes is
numbered example paragraphs and form tables" below.

## MODIFIED Requirements

### Requirement: Translations are one line per language, joined within a language
For listening, pronunciation and grammar notes, the projection SHALL build the
E face by grouping a note's translations by language:
- one line per language, in the order each language is first seen in the
  note's translations
- within a line, that language's values in stored order, joined by ` / `
- the lines joined by `<br>`, inside one `<div class="center">` wrapper

A translation without a language SHALL be grouped under a single no-language
line rather than dropped. No translation value SHALL be omitted. Word and
expression notes do NOT use this rule; their E face is built from senses.

#### Scenario: Two values in one language
- **WHEN** a listening note with translations en "hurry", en "rush" is projected
- **THEN** E is exactly `<div class="center">hurry / rush</div>`

#### Scenario: Two languages, one value each
- **WHEN** a grammar note with translations en "hurry", de "eilen" is projected
- **THEN** E is exactly `<div class="center">hurry<br>eilen</div>`

#### Scenario: Several values across several languages
- **WHEN** a listening note with translations en "hurry", de "eilen", en "rush", de "hasten" is projected
- **THEN** E is exactly `<div class="center">hurry / rush<br>eilen / hasten</div>`

#### Scenario: Unchanged for one value per language
- **GIVEN** any listening, pronunciation or grammar note that carries at most one translation per language
- **WHEN** it is projected
- **THEN** E is byte-identical to what the previous projection produced for it

#### Scenario: Language order follows first appearance
- **WHEN** a listening note with translations de "eilen", en "hurry", de "hasten" is projected
- **THEN** E is exactly `<div class="center">eilen / hasten<br>hurry</div>`

#### Scenario: A translation with no language is kept
- **WHEN** a listening note with translations en "hurry" and one value "skynde" with no language is projected
- **THEN** E contains both values, on separate lines, and neither is dropped

## ADDED Requirements

### Requirement: Transcription tones render as superscript digits
The projection SHALL render a note's transcription as `[&ensp;<ipa> ]`, where
`<ipa>` is the stored transcription with these changes:
- any leading or trailing `/`, `[`, `]` and whitespace removed
- every `¹` or `'` replaced by `<div class="sup">1</div>`
- every `²` or `"` replaced by `<div class="sup">2</div>`

A note with no transcription SHALL produce no transcription markup at all.
This applies to word, listening and pronunciation notes alike, inside the
wrappers they already use.

#### Scenario: New-style tone
- **WHEN** a word note with transcription `²lyːvə` is projected
- **THEN** N contains `<div class="supWrap">[&ensp;<div class="sup">2</div>lyːvə ]</div>`

#### Scenario: Legacy tone and slashes
- **WHEN** a pronunciation note with transcription `/'kɑːlv/` is projected
- **THEN** E contains `[&ensp;<div class="sup">1</div>kɑːlv ]`

#### Scenario: Multi-word listening transcription
- **WHEN** a listening note with transcription `deː ²ræɪnər iː ¹dɑːɡ` is projected
- **THEN** N contains `[&ensp;deː <div class="sup">2</div>ræɪnər iː <div class="sup">1</div>dɑːɡ ]` inside its `lg arialFont supWrap` wrapper

### Requirement: The word N face is the headword and its forms
For a word note the projection SHALL build N as one `<div class="center">`
holding these lines, joined by `<br>`:
1. the transcription line, as `<div class="supWrap">…</div>`, when there is
   a transcription
2. the note's `headword` verbatim, or its `text` when `headword` is empty
3. the form lines for its part of speech, each from the slots present:
   - `substantiv`: `sg_def`, `pl_indef` and `pl_def`, each on its own line
   - `adjektiv`: `nøytrum flertall` on one line, then `komparativ superlativ`
   - `verb`: `presens`, `preteritum` and `perfektum`, each on its own line
   - `adverb`: `komparativ superlativ`
   - any other part of speech: none

The projection SHALL NOT repeat the infinitive or prefix `å`/`har`. It SHALL
NOT rebuild the headword from the article, and SHALL NOT show participles or
complements on N. Absent or empty (`{}`) inflections SHALL produce the
headword line alone, never an error.

#### Scenario: Verb
- **WHEN** a word note with headword `å lyve`, transcription `²lyːvə`, pos `verb`, inflections presens `lyver`, preteritum `løy`, perfektum `har løyet`, presens_partisipp `lyvende` is projected
- **THEN** N is `<div class="center"><div class="supWrap">[&ensp;<div class="sup">2</div>lyːvə ]</div><br>å lyve<br>lyver<br>løy<br>har løyet</div>`

#### Scenario: Verb with empty inflections does not crash
- **WHEN** a word note with headword `å ta farvel`, pos `verb`, inflections `{}` and no transcription is projected
- **THEN** projection succeeds and N is `<div class="center">å ta farvel</div>`

#### Scenario: Adverb gains its comparison forms
- **WHEN** a word note with headword `fort`, pos `adverb`, inflections form `fort`, komparativ `fortere`, superlativ `fortest` is projected
- **THEN** N ends with `fort<br>fortere fortest</div>`

#### Scenario: Noun headword is not rebuilt
- **WHEN** a word note with headword `en tank`, text `tank`, pos `substantiv`, inflections article `en`, sg_def `tanken`, pl_indef `tanker`, pl_def `tankene` is projected
- **THEN** N's lines after the transcription are `en tank`, `tanken`, `tanker`, `tankene`

### Requirement: The E face of word and expression notes is numbered senses
For word and expression notes the projection SHALL build E as one
`<div class="center">` with one line per sense in stored order, joined by
`<br>`. Each line SHALL be built as follows:
- It starts with `<n>. `, where `n` is the sense's 1-based position. It is
  numbered even when the note has only one sense.
- If the sense has a complement, the line continues with
  `<span class="italic darkBlue">(<complement>)</span> `, with the stored
  complement's own outer parentheses removed.
- Then every non-empty definition value of every language, joined by ` / `:
  languages in the order `nb`, `en`, `de`, then any other language
  alphabetically; values in stored order; with no language marker.
  *(CORRECTED 2026-12-15, build session. This read "languages in the sense's
  stored order", which is unexpressible: stabbur stores `definition` as
  Postgres JSONB, which does not preserve insertion order and returns
  two-letter keys alphabetically, so `de` always led. The accepted mockup was
  rendered from a JS object literal and showed `big / large / great / groß`;
  the stored-order rule would have shipped `groß / big / large / great` on
  every mixed-language card. The explicit order reproduces what the operator
  signed off and is deterministic, which stored order never was.)*
- A sense with no definition value shows `—`.

An expression note SHALL add, after the sense lines, one unnumbered line with
its translations' texts joined by ` / `, when it has any. A note with no sense
lines and no such line SHALL have an empty E and SHALL still be minted.

#### Scenario: Several senses, mixed languages, a complement
- **WHEN** a word note's senses are [{definition: {en: ["lie", "tell lies"], de: ["lügen"]}}, {definition: {en: ["lie to someone"]}, complement: "(for noen)"}, {definition: {de: ["schwindeln"]}}]
- **THEN** E is `<div class="center">1. lie / tell lies / lügen<br>2. <span class="italic darkBlue">(for noen)</span> lie to someone<br>3. schwindeln</div>`

#### Scenario: One sense is still numbered
- **WHEN** a word note has exactly one sense with definition {en: ["big", "large"], de: ["groß"]}
- **THEN** E is `<div class="center">1. big / large / groß</div>`

#### Scenario: Language order does not follow the JSONB key order
- **WHEN** a word note has one sense with definition {de: ["groß"], en: ["big", "large", "great"]}, as Postgres returns it
- **THEN** E is `<div class="center">1. big / large / great / groß</div>`

#### Scenario: Expression with translations
- **WHEN** an expression note has senses [{definition: {en: ["not take something too literally"]}}] and translations [{lang: "en", text: "take something with a pinch of salt"}]
- **THEN** E is `<div class="center">1. not take something too literally<br>take something with a pinch of salt</div>`

#### Scenario: No senses is minted with an empty E
- **WHEN** a ready, audio-carrying word note has `senses: []`
- **THEN** it is eligible exactly as before and its E is the empty string

### Requirement: The X face of word and expression notes is numbered example paragraphs and form tables
For word and expression notes the projection SHALL build X as one
`<div class="left">` holding, in order:
1. One `<p>` per sense that has examples. Each starts with that sense's
   number (`<n>. `, the same number as on E), followed by the examples' `nb`
   texts joined by `<br>`. Example translations SHALL NOT appear. A sense
   without examples gets no paragraph, and the numbers of the other senses
   SHALL NOT shift.
2. Verb word notes with at least one participle slot: one `<p>` of
   `<div class="flex">` rows. There is one row per present slot, in the order
   `presens_partisipp`, `perfektum_partisipp`, `perfektum_partisipp_nøytrum`,
   `perfektum_partisipp_flertall`. Each row is
   `<div class="width darkBlue"><label></div><div class="width"><form></div>`,
   with the labels `pres. part.`, `perf. part.`, `perf. part. n.` and
   `perf. part. pl.`
3. Word notes with non-empty `variants`: one `<p>` of `<div class="flex">`
   rows, one per variant. Each row's cells are each a `<div class="width">`
   and hold the variant's headword followed by that variant's N form lines.

`unsorted_examples` SHALL NOT be projected. When none of the three parts has
content, X SHALL be the empty string. The card HTML SHALL use no `<table>`
element.

#### Scenario: Examples keep their sense numbers
- **WHEN** a word note has three senses with examples on senses 1 and 3 only
- **THEN** X holds two paragraphs, starting `1. ` and `3. `

#### Scenario: Participles and variants
- **WHEN** the `å lyve` verb note above also has perfektum_partisipp `løyet` and variants [{headword: "å lyge", inflections: {presens: "lyger", preteritum: "løy", perfektum: "har løyet"}}]
- **THEN** X ends with a paragraph of two participle rows (`pres. part.` / `lyvende`, `perf. part.` / `løyet`) followed by a paragraph with one row whose cells are `å lyge`, `lyger`, `løy`, `har løyet`

#### Scenario: Unsorted examples are ignored
- **WHEN** a word note has no sense examples and one unsorted example
- **THEN** X is the empty string

### Requirement: The run log reports sense coverage
Each publish run's log SHALL report how many of the pulled eligible notes carry
at least one sense, as `senses: <k> of <n> eligible notes carry senses`. It
SHALL NOT warn about a missing `examples` field.

#### Scenario: Run log line
- **WHEN** a publish run pulls 10 eligible notes, 7 of which have a non-empty `senses`
- **THEN** its log contains `senses: 7 of 10 eligible notes carry senses` and no `examples:` line
