# Spec Delta

## MODIFIED Requirements

### Requirement: Individual fields can be taken from a related note
A related note's fields SHALL be offerable individually. Each field SHALL be
a row showing a preview of the value that would be taken, and a toggle.
Staging a take SHALL NOT change anything on its own. Only committing the
merge applies it.

Takeable fields SHALL be listed in exactly this order, with no section
headers: text, lemma, part of speech, inflections, audio, IPA
(transcription), translations, examples. The audio row SHALL carry a play
button that plays the audio that would be taken. A field that is empty on
the source SHALL be shown disabled. `status`, `origin` and `import_ref` SHALL
remain untakeable.

Each take SHALL be **additive**, **joining** or **replacive**, fixed per field:
- `translations` and `examples` are **additive**. The survivor's own values
  are kept, and values it already has are not duplicated.
- text and inflections are **joining**: the result is `kept / taken` (a
  slash with a space on each side); a taken value the kept one already
  contains, compared ignoring case and whitespace, is not added; an empty
  kept value simply becomes the taken one. Inflections join slot by slot.
- lemma, part of speech, transcription and the audio reference are
  **replacive**.

A take row's preview SHALL show the value the survivor will hold after the
take.

Taking inflections SHALL also take the source's part of speech, always.

The merge sheet SHALL state in its own text which takes replace, which join
and which add.

#### Scenario: Taking context keeps the survivor's own
- **GIVEN** the survivor has the example "Hvor er doen?" and the related note has "Doet er opptatt."
- **WHEN** "examples" is taken and the merge is committed
- **THEN** the survivor's examples are ["Hvor er doen?", "Doet er opptatt."]

#### Scenario: Identical context is not duplicated
- **GIVEN** both notes have the example "Hvor er doen?"
- **WHEN** "examples" is taken and the merge is committed
- **THEN** the sentence appears once

#### Scenario: Taking inflections replaces the paradigm and the part of speech
- **GIVEN** the survivor's `bestemt entall` is "doen", the related note's is "doet", and their parts of speech differ
- **WHEN** "inflections" is taken and the merge is committed
- **THEN** the survivor's `bestemt entall` is "doen / doet", slots equal on both stay single, slots empty on the survivor take the related value, and slots only the survivor has are kept
- **AND** the survivor's part of speech is the related note's

#### Scenario: Taking text joins it
- **GIVEN** the survivor's text is "do" and the related note's is "doen"
- **WHEN** "text" is taken and the merge is committed
- **THEN** the survivor's text is "do / doen"

#### Scenario: Taking identical text changes nothing
- **GIVEN** the survivor's text is "Do" and the related note's is "do"
- **WHEN** "text" is taken and the merge is committed
- **THEN** the survivor's text is "Do"

#### Scenario: Each control says what it will do
- **WHEN** the merge sheet is shown
- **THEN** its text states that IPA, audio, lemma and part of speech replace, that text and inflections are joined, and that translations and examples are added

#### Scenario: Taking part of speech alone
- **WHEN** only "part of speech" is taken and the merge is committed
- **THEN** the survivor's part of speech is the source's, and its inflections are unchanged

#### Scenario: Listening before taking audio
- **WHEN** the operator presses play on the audio take row
- **THEN** the source note's audio plays, and nothing is staged by doing so

#### Scenario: Take order
- **WHEN** the take rows are shown
- **THEN** they read top to bottom: text, lemma, part of speech, inflections, audio, IPA, translations, examples
