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
