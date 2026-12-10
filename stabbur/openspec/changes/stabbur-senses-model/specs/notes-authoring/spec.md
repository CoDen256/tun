## MODIFIED Requirements

### Requirement: The public read API's contract is unchanged by provenance
The system SHALL NOT add `origin` or `import_ref` to the public read API's
response, and SHALL NOT offer either as a filter there, because a note's
provenance has no bearing on whether a downstream consumer should use it.
(The read API's shape does change, for the senses model only, under
`notes-read-api`.)

#### Scenario: Reading notes through the public API
- **WHEN** `GET /api/notes` is called
- **THEN** its response contains neither `origin` nor `import_ref`

#### Scenario: Attempting to filter the public API by origin
- **WHEN** `GET /api/notes` is called with an `origin` parameter
- **THEN** the parameter has no effect on which notes are returned
