# Spec Delta

## MODIFIED Requirements

### Requirement: Senses are edited inside the Meaning tab
The Meaning section SHALL hold a Senses field of compact numbered rows and,
on word and expression notes, an Unsorted examples tray.
- A closed row SHALL show its first language's pills, the complement if set,
  the other languages as faint letters and a count of its examples.
- An opened row SHALL show every language line as pills and **every**
  example, never collapsed.
- The complement SHALL be an inline editable token, empty meaning none.

No row SHALL show labels, a provider tag or a prefill tag.

#### Scenario: Opening a sense
- **WHEN** a sense with five examples is clicked
- **THEN** all five examples are visible with no "more" control

#### Scenario: Pills, not a joined string
- **WHEN** a sense with `en:["guy","bloke"]` is opened
- **THEN** its en line shows two separate pills `guy` and `bloke` and no `/` character

### Requirement: Definition suggestions are taken, merged and split by the operator
Definition suggestions SHALL stay hidden until the Senses sparkle is pressed.
They SHALL open in the suggestion sheet, which on desktop leaves the senses
visible and droppable.

Taking and merging:
- **Use** SHALL offer Add as new / Merge into each existing sense.
- Dropping a suggested sense on a sense SHALL merge it; dropping it in a gap
  SHALL add it.

Merging SHALL:
- fill missing languages;
- add to a language already present only the pills not equal to one there;
- append examples whose `nb` is not already there;
- keep an existing complement, else take the incoming one;
- offer Undo.

Labels SHALL show on sheet rows only and SHALL NOT be copied. A taken
suggestion SHALL show which sense it went to.

Senses SHALL reorder by drag. A pill SHALL drag to another sense's line, onto
a sense, or into a gap (a new sense). Examples SHALL move between senses and
the tray. On the phone the same actions SHALL be available from action
sheets, without drag.

#### Scenario: Merging a clashing language
- **WHEN** a dict.cc suggestion with `en:["to put"]` is dropped on sense ① whose `en` is `["to place"]`
- **THEN** sense ①'s `en` shows pills `to place` and `to put`, its examples gain the suggestion's examples, the suggestion row shows `Used ①`, and Undo restores ① exactly

#### Scenario: Merging an equal pill
- **WHEN** ordbokene `mann, kar` is merged into sense ① whose `nb` is `["mann"]`
- **THEN** ①'s `nb` shows exactly `mann` and `kar`, with no second `mann`

#### Scenario: Labels are not taken
- **WHEN** a suggestion labelled `i overført betydning` is added as a new sense
- **THEN** the new sense has no labels and the label text appears nowhere in the note

### Requirement: Expressions are a source of new notes, opened from a Related pill
Word and expression notes SHALL show a Related pill in the header. It opens
a drawer (side on desktop, bottom sheet on phone) listing smia's
`/expressions` candidates. Nothing about them SHALL be stored on the note
unless the operator pulls a sense line or example into a sense.

In the list:
- A row whose normalised text equals an existing note's SHALL show ✓ and
  open that note.
- Candidates whose comparison forms match SHALL merge into one row
  (`senses-editor-rehaul` SR10: no leading `å`, no pronoun/object slot
  words, parenthesised groups either removed or unwrapped).
- A Provider | Expression grouping toggle SHALL switch how rows are listed;
  in Expression grouping rows SHALL be sorted by comparison form with the
  headword's words removed.

The create popup:
- SHALL be filled only from the candidate, with no other lookup;
- SHALL default the type to `expression`;
- SHALL always show the PoS picker and every sense unfolded;
- SHALL show audio only when the candidate has `audio: true`;
- SHALL update in place on every edit;
- SHALL accept manual merges from other rows, with Undo.

Create SHALL make a separate draft note and leave the current note unchanged.

#### Scenario: Creating a word note from a particle verb
- **WHEN** the operator presses + on `ta opp`, sets type word and PoS verb, and presses Create
- **THEN** a new draft word note `ta opp` with the candidate's senses exists, the current note is unchanged, and the row shows ✓

#### Scenario: No extra lookups
- **WHEN** the popup is open for a candidate without audio
- **THEN** no ipa, inflections, translations, definitions or tts request has been made

#### Scenario: Default type
- **WHEN** + is pressed on dict.cc `å ta fyr`, which carries `pos: verb`
- **THEN** the popup's type is `expression`

#### Scenario: Spelling variants are one row
- **WHEN** the drawer is open on `falle`
- **THEN** `falle så lang man er`, `å falle så lang en er` and `falle så lang en er` appear as exactly one row

## ADDED Requirements

### Requirement: Examples and pills are deleted directly, with multi-step undo
× on an example or a pill (desktop), or Delete in its action sheet (phone),
SHALL delete it at once and show a "Deleted · Undo" toast. An undo/redo pair
beside the Senses label SHALL step back and forth through every senses edit
of the open note, one action per step.

#### Scenario: Delete then undo twice
- **WHEN** the operator deletes example `en hyggelig fyr`, then deletes pill `bloke`, then presses ↶ twice
- **THEN** both the example and the pill are back where they were, and ↷ re-applies the first delete

### Requirement: Suggested examples are taken one at a time
Every Senses-sheet row SHALL show its examples under its pills. Each example
SHALL be takeable alone into a sense or the Unsorted tray (desktop: drag or
Use; phone: Use), and SHALL then show where it went.

#### Scenario: One example of ild
- **WHEN** the operator takes only `har du fyr?` from ordbokene's `ild` row into sense ②
- **THEN** ② gains exactly that example, no pill changes, and the example shows `Used ②` while `sette fyr på` does not

### Requirement: Expression sense lines and examples are pulled into senses as examples
In the Related drawer, each sense line of a candidate and each of its
examples SHALL be pullable into a sense or the Unsorted tray (desktop: drag
or Use; phone: Use). A pulled example lands as itself. A pulled sense line
SHALL become the example `{nb: expression [+ " " + complement], en?, de?}`,
with a Norwegian-only explanation appended to `nb` in brackets.

#### Scenario: A Norwegian-only sense line
- **WHEN** ordbokene's `i fyr og flamme` line `sterkt oppglødd` is pulled into sense ①
- **THEN** ① gains the example `i fyr og flamme (sterkt oppglødd)`

#### Scenario: A translated sense line
- **WHEN** dict.cc's `Har du fyr?` line is pulled into Unsorted
- **THEN** the tray gains `{nb:"Har du fyr?", en:"Have you got a light?", de:"Hast du ein Feuerzeug?"}`

### Requirement: The Senses sheet and the Related drawer take a query
Both SHALL show the shared query field and ↻ in every grouping. In Provider
grouping each provider box SHALL carry ✎ query, which overrides the query for
that provider alone and still applies after switching grouping.

#### Scenario: One provider re-queried in the drawer
- **WHEN** on note `falle` dict.cc's ✎ query is set to `falle for`
- **THEN** dict.cc's box lists `falle for …` expressions while the other providers still answer `falle`
