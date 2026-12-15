## ADDED Requirements

### Requirement: Stored definitions and transcriptions can be normalized by an operator-run command
stabbur SHALL provide a command with a dry-run mode and an apply mode that,
for every note:
- removes every `{…}` group, and every bracket made only of German case
  markers, from each value of each `senses[].definition` language list;
  merges values that become equal by the pill comparison; and drops values
  that become empty;
- replaces `transcription` with smia's `/ipa/normalize` answer.

The dry run SHALL write nothing and SHALL list each affected note with each
changed field as before → after, and totals. Apply SHALL update each changed
note's modification timestamp. Running apply twice SHALL change nothing the
second time. Values hidden by the note's current type SHALL be normalized
too.

#### Scenario: Gender marks removed
- **GIVEN** a word note whose sense has `definition.de: ["Kerl {m}", "Typ {m}"]`
- **WHEN** the command runs with apply
- **THEN** the sense reads `["Kerl", "Typ"]` and the note's `updated_at` has advanced

#### Scenario: Pills that become equal merge
- **GIVEN** a sense with `definition.de: ["Typ {m}", "Typ"]`
- **WHEN** the command runs with apply
- **THEN** the sense reads `["Typ"]`

#### Scenario: Dry run changes nothing
- **WHEN** the command runs with dry-run
- **THEN** it prints the affected notes and totals, and no note's content or `updated_at` changes

#### Scenario: Idempotent
- **WHEN** apply has run once and runs again
- **THEN** it reports zero affected notes

### Requirement: A word note holds alternative spellings
A word note SHALL hold `variants`, a list of `{headword, inflections}`,
defaulting to empty. `inflections` has the same form as the note's own.
`variants` SHALL be a word-type field. Another type hides it and never deletes
it. Part of speech, senses, transcription and audio stay note-level and
describe the primary spelling.

#### Scenario: Saved and read back
- **WHEN** a word note is saved with `variants: [{headword: "å lyge", inflections: {presens: "lyger", preteritum: "løy", perfektum: "har løyet"}}]`
- **THEN** `GET /api/notes/<id>` returns exactly that `variants`

#### Scenario: Type change round trip
- **WHEN** a word note with one variant is changed to expression, saved, and changed back to word
- **THEN** the variant is still there
