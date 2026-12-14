## ADDED Requirements

### Requirement: The editor shows only the fields of the note's type
The editor SHALL show, for each note type, exactly the fields that
`notes-schema` "Each note type carries its own set of fields" assigns to it.
This applies on desktop and phone:
- the Word section/tab (headword, part of speech, inflections) only on `word`;
- the IPA field on every type except `grammar`;
- the senses and unsorted examples only on `word` and `expression`;
- the machine Translations field on every type except `word`;
- the Grammar section/tab only on `grammar`.

A section with no fields for the type SHALL NOT be shown, not even empty.

#### Scenario: A grammar note
- **WHEN** a grammar note is opened
- **THEN** no Word section, no IPA field, no senses and no examples are shown; Audio, Translations and the grammar rule are

#### Scenario: Switching type in the editor
- **WHEN** the type pill of an open word note with senses is switched to `listening`
- **THEN** the Word section and the senses disappear, Translations appears, and switching back to `word` shows the same senses again

### Requirement: A word note's Prefill passes an inflection gate
On a word note, Prefill SHALL first query `/inflections` with the note's
text as written and show smia's candidates in the inflection-suggestion row
layout, then wait. This SHALL happen on every Prefill, including on notes
that already have a headword and part of speech; a stored value is shown as
the used row.

The operator SHALL be able to:
- Use another candidate;
- Edit the headword, part of speech and paradigm by hand;
- Continue.

Only Continue (or the configured automatic continue) SHALL start the second
stage. Second-stage lookups SHALL query the agreed headword with the part
of speech as smia's hint.

#### Scenario: Picking the other reading
- **WHEN** Prefill runs on a word note `tanken` and the operator Uses the `tank` row and presses Continue
- **THEN** the headword is `tank`, the PoS is `substantiv`, and the definitions lookup's query is built from `tank`, not `tanken`

#### Scenario: Not continued yet
- **WHEN** the gate is showing and the operator has not continued
- **THEN** no definitions, audio or expressions lookups have been sent (unless configured for stage 1)

### Requirement: Field labels carry no provider badge
The editor SHALL NOT show which provider filled a field beside the field's
label, for any field, nor any stage marker.

#### Scenario: After Prefill
- **WHEN** Prefill has filled the headword, PoS, paradigm and IPA
- **THEN** no field label shows a provider name

### Requirement: Senses are edited inside the Meaning tab
The Meaning section SHALL hold a Senses field of compact numbered rows and,
on word and expression notes, an Unsorted examples tray.
- A closed row SHALL show the definition, the complement if set and a count
  of its examples.
- An opened row SHALL show every language line and **every** example, never
  collapsed.
- The complement SHALL be an inline editable token, empty meaning none.

No row SHALL show labels, a provider tag or a prefill tag.

#### Scenario: Opening a sense
- **WHEN** a sense with five examples is clicked
- **THEN** all five examples are visible with no "more" control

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
- join a language already present with ` / `;
- append examples;
- keep an existing complement, else take the incoming one;
- offer Undo.

Labels SHALL show on sheet rows only and SHALL NOT be copied. A taken
suggestion SHALL show which sense it went to.

Senses SHALL reorder by drag. A language line dragged out SHALL become a new
sense. Examples SHALL move between senses and the tray. On the phone the same
actions SHALL be available from menus, without drag.

#### Scenario: Merging a clashing language
- **WHEN** a dict.cc suggestion with `en: "to put"` is dropped on sense ① whose `en` is `to place`
- **THEN** sense ①'s `en` reads `to place / to put`, its examples gain the suggestion's examples, the suggestion row shows `Used ①`, and Undo restores ① exactly

#### Scenario: Labels are not taken
- **WHEN** a suggestion labelled `i overført betydning` is added as a new sense
- **THEN** the new sense has no labels and the label text appears nowhere in the note

### Requirement: Expressions are a source of new notes, opened from a Related pill
Word and expression notes SHALL show a Related pill in the header. It opens
a drawer (side on desktop, bottom sheet on phone) listing smia's
`/expressions` candidates. Nothing about them SHALL be stored on the note.

In the list:
- A row whose normalised text equals an existing note's SHALL show ✓ and
  open that note.
- Identical expressions from several providers SHALL merge.
- A Provider | Expression grouping toggle SHALL switch how rows are listed.

The create popup:
- SHALL be filled only from the candidate, with no other lookup;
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
