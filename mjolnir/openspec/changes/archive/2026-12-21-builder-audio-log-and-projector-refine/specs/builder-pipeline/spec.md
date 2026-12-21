## MODIFIED Requirements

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

**The `-et`/`-a` collapse.** stabbur stores alternative forms of one slot
joined by `/`. In the `preteritum` and `perfektum` slots **only**, when one
alternative ends in `-et` and another is that same form with the `-et`
replaced by `-a`, the projection SHALL render the `-et` alternative with
`(-a)` appended and SHALL drop the `-a` alternative. The pair SHALL be
recognised regardless of which side of the `/` each form is stored on. Any
alternative that is not part of such a pair SHALL be left exactly as stored,
and no other inflection slot SHALL be affected. A slot holding a multi-word
form collapses on its final word, so `har samlet/har samla` yields
`har samlet(-a)` and not a duplicated `har`.

The same rule SHALL apply to a variant's own form lines, which are built
through this requirement with the note's part of speech.

#### Scenario: Verb
- **WHEN** a word note with headword `å lyve`, transcription `²lyːvə`, pos `verb`, inflections presens `lyver`, preteritum `løy`, perfektum `har løyet`, presens_partisipp `lyvende` is projected
- **THEN** N is `<div class="center"><div class="supWrap">[&ensp;<div class="sup">2</div>lyːvə ]</div><br>å lyve<br>lyver<br>løy<br>har løyet</div>`

#### Scenario: A preteritum/perfektum -et//-a pair collapses
- **WHEN** a word note with headword `å samle`, pos `verb`, inflections presens `samler`, preteritum `samlet/samla`, perfektum `har samlet/har samla` is projected
- **THEN** N's form lines are `samler`, `samlet(-a)` and `har samlet(-a)`

#### Scenario: The -a form is recognised stored first
- **WHEN** the same note stores preteritum as `samla/samlet` and perfektum as `har samla/har samlet`
- **THEN** N's form lines are identical to the previous scenario — `samlet(-a)` and `har samlet(-a)`

#### Scenario: Alternatives that are not an -et//-a pair are untouched
- **WHEN** a word note's preteritum is `fór/farte`
- **THEN** N shows `fór/farte` exactly as stored

#### Scenario: No other slot collapses
- **WHEN** a word note's `presens` is stored as `samlet/samla`
- **THEN** N shows `samlet/samla` exactly as stored, because the collapse applies only to preteritum and perfektum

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
For word and expression notes the projection SHALL build E as one line per
**surviving** sense, joined by `<br>`. A word note's lines are wrapped in a
plain `<div>`; an expression note's are wrapped in `<div class="center">`.

**Which senses survive.** A sense that has neither a Norwegian definition
value nor any example SHALL be dropped entirely — from E and from X alike. It
carries nothing to read and its number only interrupts the ones around it.

**How they are numbered.** The surviving senses SHALL be numbered `1`, `2`,
`3` … contiguously in stored order, with no gaps where a dropped sense was.
E and X SHALL derive their numbers from the same surviving sequence, so a
sense's number is the same on both faces.
*(CHANGED by `builder-audio-log-and-projector-refine`. Previously a sense
with no definition rendered as `n. —` specifically to hold its number
steady for X. With empty senses now dropped outright, holding the number has
nothing left to hold, and both faces renumber together instead.)*

Each line SHALL be built as follows:
- It starts with `<n>. `, where `n` is the sense's 1-based position **among
  the survivors**. It is numbered even when only one sense survives.
- If the sense has a complement, the line continues with
  `<span class="italic darkBlue">(<complement>)</span> `, with the stored
  complement's own outer parentheses removed.
- Then the sense's Norwegian definition values — the `nb` key, or `no` where
  that is what is stored — joined by ` / `, in stored order, with no language
  marker. The `nb` list is NOT truncated.
  *(CORRECTED against shipped behaviour by
  `builder-audio-log-and-projector-refine`. This requirement previously read
  "every non-empty definition value of every language … in the order `nb`,
  `en`, `de`, then any other language alphabetically". That has not been the
  shipped behaviour since the projector was hand-revised after
  `projector-senses-model` was archived: E is Norwegian-only, and the
  English/German definitions moved to the X paragraph header. The spec is
  corrected here to the behaviour the operator actually runs, rather than the
  code being reverted to the spec.)*

An expression note SHALL add, after the sense lines, one unnumbered line with
its translations' texts joined by ` / `, when it has any. A note with no
surviving sense lines and no such line SHALL have an empty E and SHALL still
be minted.

#### Scenario: Several senses, Norwegian definitions, a complement
- **WHEN** a word note's senses are [{definition: {nb: ["lyve", "fare med løgn"]}}, {definition: {nb: ["lyve for noen"]}, complement: "(for noen)"}]
- **THEN** E is `<div>1. lyve / fare med løgn<br>2. <span class="italic darkBlue">(for noen)</span> lyve for noen</div>`

#### Scenario: One sense is still numbered
- **WHEN** a word note has exactly one surviving sense with definition {nb: ["stor", "diger"]}
- **THEN** E is `<div>1. stor / diger</div>`

#### Scenario: An English/German-only definition does not reach E
- **WHEN** a word note's sense has definition {en: ["big"], de: ["groß"]} and at least one example
- **THEN** that sense contributes no definition text to E, and its English and German values appear on X instead

#### Scenario: An empty sense is dropped and the rest renumber
- **WHEN** a word note has three senses and the second has no Norwegian definition and no examples
- **THEN** E holds two lines numbered `1.` and `2.`, the third sense having become the second

#### Scenario: A sense with no definition but with examples survives
- **WHEN** a sense has no Norwegian definition but does have examples
- **THEN** it is NOT dropped: it keeps its place in the numbering and its E line shows `—` where its definition would be

#### Scenario: Expression with translations
- **WHEN** an expression note has senses [{definition: {nb: ["ikke ta noe bokstavelig"]}}] and translations [{lang: "en", text: "take something with a pinch of salt"}]
- **THEN** E is `<div class="center">1. ikke ta noe bokstavelig<br>take something with a pinch of salt</div>`

#### Scenario: No senses is minted with an empty E
- **WHEN** a ready, audio-carrying word note has `senses: []`
- **THEN** it is eligible exactly as before and its E is the empty string

### Requirement: The X face of word and expression notes is numbered example paragraphs and variants
For word and expression notes the projection SHALL build X as one
`<div class="left">` holding, in order:

1. One `<p>` per **surviving** sense that has at least one example. Each
   paragraph starts with that sense's number (`<n>. `, the same number as on
   E), followed by that sense's English and German definitions in `<i>`, a
   `<br>`, and then the example sentence. A sense without examples gets no
   paragraph, and the surviving senses' numbers SHALL NOT shift because of it.

   - **One example only.** Each sense SHALL contribute its **first** example's
     `nb` text and no other. *(CHANGED by
     `builder-audio-log-and-projector-refine`; previously all of a sense's
     `nb` texts were joined by `<br>`.)*
   - **Sentence form.** Each example sentence SHALL be rendered with its
     first character upper-cased and a `.` appended. A sentence already
     ending in `.`, `!`, `?`, `…`, or a closing quote following one of those,
     SHALL keep its own terminator rather than gaining a second. *(ADDED by
     `builder-audio-log-and-projector-refine`.)*
   - **One value per foreign language.** The paragraph header SHALL show at
     most the **first** `en` value and at most the **first** `de` value, `en`
     before `de`, joined by ` / `. *(CHANGED by
     `builder-audio-log-and-projector-refine`; previously every `en` and `de`
     value was shown.)* A sense with no `en` or `de` value gets an empty
     header rather than no paragraph.
   - Example translations SHALL NOT appear. `unsorted_examples` SHALL NOT be
     projected.

2. Word notes with non-empty `variants`: one `<p class="blue">` holding each
   variant as a centred block — the variant's headword followed by that
   variant's N form lines, read with the note's part of speech — with the
   blocks joined by `<br>`.
   *(CORRECTED against shipped behaviour by
   `builder-audio-log-and-projector-refine`. This requirement previously
   described variants as `<div class="flex">` rows of `<div class="width">`
   cells; the shipped projector has rendered them as centred blocks since the
   hand revision that followed `projector-senses-model`. Corrected to what
   the operator runs.)*

When neither part has content, X SHALL be the empty string. The card HTML
SHALL use no `<table>` element.

#### Scenario: Examples keep their surviving sense numbers
- **WHEN** a word note has three surviving senses with examples on senses 1 and 3 only
- **THEN** X holds two paragraphs, starting `1. ` and `3. `

#### Scenario: Only the first example of a sense is shown
- **WHEN** a sense has examples with `nb` texts `han samler på frimerker`, `vi samlet inn penger` and `de samles hver fredag`
- **THEN** that sense's paragraph holds exactly one sentence, `Han samler på frimerker.`

#### Scenario: A sentence is capitalised and terminated
- **WHEN** a sense's first example's `nb` text is `han samler på frimerker`
- **THEN** the paragraph shows `Han samler på frimerker.`

#### Scenario: An already-terminated sentence is not double-punctuated
- **WHEN** a sense's first example's `nb` text is `Samler du på frimerker?`
- **THEN** the paragraph shows `Samler du på frimerker?` unchanged

#### Scenario: Foreign definitions are truncated to one value each
- **WHEN** a sense has definition {nb: ["stor"], en: ["big", "large", "great"], de: ["groß", "riesig"]} and an example
- **THEN** the paragraph's header is `<i>big / groß</i>`, while E still shows the full `nb` list

#### Scenario: Variants
- **WHEN** the `å lyve` verb note has variants [{headword: "å lyge", inflections: {presens: "lyger", preteritum: "løy", perfektum: "har løyet"}}]
- **THEN** X ends with a `<p class="blue">` holding a centred block of `å lyge`, `lyger`, `løy`, `har løyet`

#### Scenario: Unsorted examples are ignored
- **WHEN** a word note has no sense examples and one unsorted example
- **THEN** X is the empty string

## REMOVED Requirements

### Requirement: The verb participle table on X
**Reason**: Operator decision (batch `refurbishing-fixes`, design session
2026-12-20, accepted against `mockups/card-projection-refine.html`). The
present and perfect participles, and the neuter/plural perfect pair, are
forms the operator reads past rather than reads; they crowd the back of every
verb card without being what the card is quizzing. The presens/preteritum/
perfektum lines on the N face carry the verb's inflection and are kept.

**Migration**: None required on the device — the block simply stops being
projected, and the next publish rewrites every affected verb card's X face
through the existing content-regeneration path. The `presens_partisipp`,
`perfektum_partisipp`, `perfektum_partisipp_nøytrum` and
`perfektum_partisipp_flertall` slots continue to be stored by stabbur and are
simply no longer read by the projection.

*(This requirement was never a standalone `### Requirement:` header — it was
part 2 of "The X face of word and expression notes is numbered example
paragraphs and form tables", whose remaining parts are carried above under
its new name. It is recorded here so the removal is explicit rather than
silently dropped from a MODIFIED body.)*
