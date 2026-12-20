## ADDED Requirements

### Requirement: A ready note's content leaves into a new draft without un-readying it
The system SHALL provide one operation that, in a single transaction, creates a
new `draft` note holding a `ready` note's current content, replaces that ready
note's content from a same-type draft the caller picked, and deletes the picked
draft. The ready note SHALL keep its id, its `ready` status and its type.

The operation's type argument SHALL be optional: omitted, or equal to the
note's own type, it SHALL perform the transaction with no type change — which
is how a ready note's content is taken back for rework. Given a different type
it SHALL perform the type change already specified by `note-editor`
("Changing a ready note's type moves its content"). Both forms are the same
operation.

The operation SHALL be rejected for a note that is not a live `ready` note, for
a replacement that is not a live draft of the resulting type, and for values
whose `source_lang` differs from the note's. At no point SHALL the ready note's
`status` be `draft`, including inside the transaction — this operation is not
an exception to "a ready note never goes back to draft", it is how a ready
note's content leaves without one.

#### Scenario: Taking a ready note's content back
- **GIVEN** ready word note `R` reading `samle`, and live word draft `P` reading `å samle`
- **WHEN** the operation is called on `R` with `P` as the replacement and no type
- **THEN** a new word draft holding `samle`'s content exists, `R` reads `å samle` and is still `ready` with the same id and type, and `P` no longer exists

#### Scenario: The same call with the note's own type
- **WHEN** the operation is called on a ready word note with the type `word`
- **THEN** it behaves exactly as calling it with no type at all

#### Scenario: Still not an un-readying
- **GIVEN** ready note `R`
- **WHEN** the operation completes
- **THEN** `GET` on `R` returns `status: "ready"`, and `PATCH` on `R` with `status: "draft"` still answers `409`

#### Scenario: Rejected without a replacement
- **WHEN** the operation is called on a ready note with no replacement draft, or with one of another type, or with one that is a tombstone
- **THEN** it is rejected and neither note changes

#### Scenario: Rejected on a draft
- **WHEN** the operation is called on a note whose status is `draft`
- **THEN** it is rejected and nothing changes
