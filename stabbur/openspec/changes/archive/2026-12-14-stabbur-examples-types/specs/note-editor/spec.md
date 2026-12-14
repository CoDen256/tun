# Spec Delta — note-editor

## MODIFIED Requirements

### Requirement: An example candidate shows the provenance its provider reports
Each example candidate in the Examples sheet SHALL be shown exactly as in
`mockups/stabbur-examples-types.html`: a type icon before the sentence (one
distinct icon and colour each for expression, example, quotation and
sentence, with the type name as its tooltip), the sentence, then the
candidate's part of speech abbreviated (subst, adj, verb, adv, prep, konj) —
accented when it equals the note's part of speech, muted otherwise. Below,
the translation on its own line — English, then German, joined with `/`,
without language labels — and the sense on the line after it. A candidate
that reports a recording SHALL show a small muted speaker mark after its part
of speech (or after the sentence when it has none), with the tooltip
"Recording available"; the sheet SHALL NOT fetch or play that recording.
No field SHALL carry a text label ("en", "sense", "source"), and the
sub-source SHALL NOT be shown. Each line SHALL be shown only when the
provider reports it, with no placeholder in its place. An expression's own
examples SHALL NOT be listed in the sheet.

#### Scenario: A dictionary provider's candidate
- **WHEN** ordbokene returns the expression `Gå stille i dørene.` with sense `fare varsomt fram; tie` and pos adjektiv, on a note whose pos is adjektiv
- **THEN** the row shows the expression icon, the sentence, an accented `adj`, and the sense on the line below, with no label in front of it

#### Scenario: A corpus provider's candidate
- **WHEN** tatoeba returns `Hun er en stille kvinne.` with `translations.en` `She is a quiet woman.` and source `tatoeba`
- **THEN** the row shows the sentence icon, the sentence and the translation below it, and the word `tatoeba` appears nowhere in the row

#### Scenario: A provider reports neither
- **WHEN** a provider returns a candidate with no translation, no sense and no pos
- **THEN** only the type icon and the sentence are shown, with no empty line or placeholder

#### Scenario: Translation above sense
- **WHEN** a candidate carries both a translation and a sense
- **THEN** the translation is on the line directly below the sentence and the sense on the line below that

### Requirement: The number of example candidates requested is an operator control
Every examples lookup, whether started by prefill or by opening the sheet,
SHALL request the **sheet sentence count** (K) from each enabled examples
provider, together with the note's part of speech as the ordering hint when
the note has a canonical one, so one answer serves both and opening the sheet
after a prefill asks no provider again. The sheet SHALL list each provider's
whole answer: all its expressions and up to K other candidates.

Prefill SHALL take, in the Examples provider order: first **every**
expression from each provider whose Expressions switch is on; then the
first N non-expression candidates of each provider, N being that provider's
Prefill count (0 takes none). A provider that returns fewer than N
contributes what it has, and the shortfall SHALL NOT be backfilled from any
other provider. A provider switched off in Provider order contributes
nothing.

Because the requested count and the hint form part of the lookup's cache
identity, changing K or the note's part of speech SHALL be treated as a new
lookup.

#### Scenario: A full grid
- **GIVEN** expressions on for ordbokene only, counts ordbokene 2 and kaikki 1 (others 0), and a note `stille` (adjektiv) with no examples
- **WHEN** the operator prefills
- **THEN** the note's examples are every ordbokene expression first, then ordbokene's first two non-expression candidates, then kaikki's first — in that order

#### Scenario: A short provider is not backfilled
- **GIVEN** ordbokene's count is 3 and it returns only one non-expression candidate, and kaikki's count is 1
- **WHEN** the operator prefills
- **THEN** ordbokene contributes one non-expression row and kaikki one; no extra row comes from kaikki or any other provider

#### Scenario: Providers beyond N are not used by prefill
- **GIVEN** leipzig's count is 0 and its expressions switch is off
- **WHEN** the operator prefills examples
- **THEN** no example row comes from leipzig, though the sheet still lists leipzig's candidates

#### Scenario: The sheet shows more than prefill takes
- **GIVEN** counts of 1 per provider and Sentences in the suggestion sheet 5
- **WHEN** the operator prefills a note and then opens the Examples sheet
- **THEN** each provider box lists all its expressions and up to five other candidates, without any new examples request being made when the sheet opens

#### Scenario: Asking for more
- **WHEN** the operator raises Sentences in the suggestion sheet and opens the sheet on a note again
- **THEN** each provider is queried again for that many candidates, as a fresh lookup

#### Scenario: The note's part of speech is sent
- **WHEN** the Examples sheet opens on a note whose part of speech is adjektiv
- **THEN** every examples request stabbur sends to smia carries `pos: "adjektiv"`

## ADDED Requirements

### Requirement: Any expression candidate can become its own expression note
Every `expression` row in the Examples sheet, from any provider, SHALL carry
a compact + button ("New expression note"). It SHALL open a dialog,
prefilled and fully editable, with: Text = the expression lower-cased with a
final `.` or `!` removed; type `expression`; Translations `en` = the
candidate's English translation, `de` = its German translation and `nb` =
the candidate's sense, each only when present; Examples = the expression's own examples, or an empty list with the
line "<provider> gave no examples for this expression". Create SHALL make a
new draft note with those values and SHALL NOT change the open note; a toast
"Created expression note “<text>”" with an Open action SHALL follow, and the
row's + SHALL become a ✓ that opens the new note. Cancel or Escape SHALL
close the dialog without creating anything.

When the candidate reports a recording, the dialog SHALL also show an
**Audio** section listing the recordings smia's `/tts` returns for that
expression from the same provider, each playable and selectable, the first
preselected, with a final "No audio" option; Create SHALL store the chosen
recording as the new note's audio. Without a reported recording the dialog
SHALL show no Audio section and SHALL NOT call `/tts`.

#### Scenario: From a dictionary expression
- **WHEN** the operator presses + on ordbokene's `Gå stille i dørene.`
- **THEN** the dialog shows Text `gå stille i dørene`, type expression, translation `nb` = `fare varsomt fram; tie`, and that expression's examples

#### Scenario: Provider without examples
- **WHEN** the operator presses + on lexin's `Ti stille!`
- **THEN** the dialog shows Text `ti stille`, nb `vær stille!`, and the empty Examples line naming lexin

#### Scenario: Create leaves the current note alone
- **WHEN** the operator presses Create
- **THEN** a draft expression note `gå stille i dørene` exists with those translations and examples, the open note `stille` is unchanged, a toast with Open appears, and the row shows ✓

### Requirement: Example candidates can be filtered by type
The Examples sheet SHALL show, above the provider boxes, filter chips All,
Expressions, Examples, Quotations and Sentences, each with its type icon and
the number of candidates of that type across all boxes. Choosing a type SHALL
show only that type's rows in every box; a box left empty SHALL say
"No <type> from <provider>".

#### Scenario: Expressions only
- **WHEN** the operator chooses Expressions
- **THEN** every box lists only expression rows, and kaikki's box says "No expressions from kaikki"

#### Scenario: dict.cc expression with both languages and audio
- **WHEN** the operator presses + on dictcc_api's `Ti nå stille!`
- **THEN** the dialog shows Text `ti nå stille`, `en` = `Shut up!`, `de` = `Schweig!/Sei still!`, the empty Examples line naming dictcc_api, and an Audio section whose first recording is selected and whose last option is "No audio"

#### Scenario: Chosen recording becomes the note's audio
- **WHEN** the operator keeps the preselected recording and presses Create
- **THEN** the new expression note has audio, and playing it plays that recording
