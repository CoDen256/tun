## MODIFIED Requirements

### Requirement: Notes can be created, read, updated, and conditionally deleted
The system SHALL provide create, read, and update operations on notes, and
SHALL restrict hard deletion to notes that have never reached `status=ready`.
A deletion requested for a `ready` note SHALL be rejected and SHALL change
nothing. A ready note leaves only by being replaced from a draft
(`similar-notes`: "A ready note is merged away by replacing it", and
`note-editor`: "Deleting a ready note replaces it"). No new tombstone is ever
created. Tombstones that already exist stay as they are (D176).

#### Scenario: Creating a note
- **WHEN** a new note is submitted with required fields (`type`,
  `source_lang`, `text`)
- **THEN** it is created with `status=draft` unless explicitly set otherwise

#### Scenario: Editing a note after it reached ready
- **WHEN** a note with `status=ready` is edited
- **THEN** the edit succeeds and the note's `status` remains unaffected
  unless explicitly changed

#### Scenario: Attempting to hard-delete a ready note
- **WHEN** a deletion is requested for a note with `status=ready`
- **THEN** the request is rejected, the note is unchanged, and no deletion timestamp is set
