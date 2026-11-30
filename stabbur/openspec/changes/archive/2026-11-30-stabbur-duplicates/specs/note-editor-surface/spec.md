# Spec Delta

## MODIFIED Requirements

### Requirement: On a phone the editor is four tabs with done-markers
At phone width the editor SHALL present segmented tabs, sticky under the
headword:
- **Word:** part of speech, lemma, inflections.
- **Sound:** audio, IPA.
- **Meaning:** translations, examples.
- **Grammar:** grammar rule — present **only** when the note's type is
  grammar or a grammar rule is linked to the note.

When the Grammar tab is absent, the Meaning tab SHALL end with a quiet
"No grammar rule · + Link a rule" row; linking a rule from it makes the
Grammar tab appear. On a non-grammar note with a linked rule, the Grammar
tab SHALL offer to unlink it, after which the tab disappears.

Each tab SHALL carry a marker:
- a filled dot when every applicable field in it is filled
- otherwise `filled/applicable` (e.g. `1/2`)

Inflections count as applicable only when the part of speech has a
paradigm.

#### Scenario: Marker updates live
- **GIVEN** the Meaning tab shows `1/2` because the note has translations but no examples
- **WHEN** the operator adds an example
- **THEN** the Meaning marker becomes a filled dot without leaving the tab

#### Scenario: Grammar is optional on a word
- **WHEN** a note of type word without a rule is shown on a phone
- **THEN** only the Word, Sound and Meaning tabs are shown, and Meaning ends with "+ Link a rule"

#### Scenario: Grammar note
- **WHEN** a note of type grammar is shown on a phone
- **THEN** the Grammar tab is shown

#### Scenario: Word with a linked rule
- **WHEN** a word note with a linked grammar rule is shown on a phone
- **THEN** the Grammar tab is shown
