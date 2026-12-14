## ADDED Requirements

### Requirement: Transcription suggestions are shown grouped by smia's dialects
The transcription suggestions SHALL group smia's flat `candidates` list by each candidate's `dialect` and show all six dialect sections — rendering a section with no candidate as empty — each section's
candidates in smia's order. stabbur SHALL NOT re-order, strip, merge or assemble them.
Each candidate's PoS list and place, when present, SHALL be visible. A candidate
flagged `partial` SHALL be visibly marked as partial.

The lookup SHALL send the note's part of speech as smia's `pos` hint whenever the note
has one.

#### Scenario: Groups in smia's order
- **GIVEN** a verb note with text `tømmer`
- **WHEN** the transcription suggestions are opened with nst
- **THEN** the standard group's first row reads `"tœmːər`
- **AND** a row for each of the six dialects is reachable

#### Scenario: Partial is marked
- **GIVEN** a phrase for which smia returns a `partial` candidate in some group
- **WHEN** that group is shown
- **THEN** the candidate shows its `…` gap and a partial marker

### Requirement: Using a transcription candidate replaces the field
Using any transcription candidate SHALL replace the transcription field with that
candidate's `ipa` exactly as smia returned it. The field SHALL be displayed exactly as
stored, with no added `/…/` delimiters.

#### Scenario: Replace, not append
- **GIVEN** a transcription field holding `'seː`
- **WHEN** the candidate `'tɑː 'poː` is used
- **THEN** the field holds exactly `'tɑː 'poː`

### Requirement: Stored transcriptions are migrated once to smia's notation
A one-time migration SHALL rewrite every note's non-empty `transcription` to the value
smia's IPA normaliser returns for it. It changes notation only: delimiters, dots, tone
digits and tone accents. A dry run SHALL list every value that would change, with note
id, before and after, and SHALL write nothing. The apply step SHALL write only the
values that change.

#### Scenario: Dry run writes nothing
- **GIVEN** a note whose transcription is `/¹ʋatnə/`
- **WHEN** the migration runs as a dry run
- **THEN** it lists that note with before `/¹ʋatnə/` and after `'ʋatnə`
- **AND** the stored value is still `/¹ʋatnə/`

#### Scenario: Apply
- **WHEN** the migration runs with apply
- **THEN** the note's transcription is `'ʋatnə`
- **AND** a note already holding `'seː` is not written

## REMOVED Requirements

### Requirement: Using a transcription candidate adds to the field
**Reason**: smia now assembles phrases per dialect group. Building a phrase by
appending tokens on the client is gone.
**Migration**: Use the phrase candidate smia returns.

### Requirement: A transcription's variety is available on hover only
**Reason**: smia no longer returns a `variety` string. The dialect is the group the
candidate is in.
**Migration**: None.
