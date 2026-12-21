# notes-authoring

## Purpose

TBD — defines the direct create/read/update/conditional-delete surface for
authoring notes, deliberately kept minimal and excluding any capture,
enrichment, or bulk-review workflow.

## Requirements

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
- **THEN** the edit succeeds and the note's `status` stays `ready` (see "A
  ready note never goes back to draft and never changes type in place")

#### Scenario: Attempting to hard-delete a ready note
- **WHEN** a deletion is requested for a note with `status=ready`
- **THEN** the request is rejected, the note is unchanged, and no deletion timestamp is set

### Requirement: A ready note never goes back to draft and never changes type in place
Once a note is `ready`, the system SHALL keep it `ready` and SHALL keep its
type (D176; operator, 2026-12-15). An update that would set a `ready` note's
`status` to anything other than `ready`, or change its `type` in place, SHALL
be rejected with `409` and SHALL change nothing. This SHALL hold for every
write path, including the survivor values of a merge. A ready note's content
leaves only by being replaced from a same-type draft, and its type changes
only by moving its content into a new draft (`note-editor`: "Changing a ready
note's type moves its content"). No interface SHALL un-ready a note: triage's
"Back to previous" over an accepted note reopens it still `ready`.

#### Scenario: Setting a ready note back to draft
- **GIVEN** note `å ta farvel` with `status=ready`
- **WHEN** `PATCH /api/notes/<id>` is sent with `status: "draft"`
- **THEN** the response is `409`, and `GET /api/notes/<id>` still returns `status: "ready"` with the content unchanged

#### Scenario: Changing a ready note's type in place
- **GIVEN** ready word note `å ta farvel`
- **WHEN** `PATCH /api/notes/<id>` is sent with `type: "expression"`
- **THEN** the response is `409` and the note is still a ready word

#### Scenario: Through a merge's survivor values
- **WHEN** a merge whose survivor is a `ready` note sends survivor values with `status: "draft"` or another `type`
- **THEN** the merge is rejected with `409` and nothing changes

#### Scenario: Editing other fields of a ready note
- **WHEN** a ready note is saved with a changed translation and `status: "ready"`
- **THEN** the save succeeds and the note stays `ready`

#### Scenario: Triage Back over an accepted note
- **GIVEN** the operator accepted a draft in triage, making it `ready`
- **WHEN** the operator uses "Back to previous"
- **THEN** that note reopens and is still `ready`

### Requirement: Authoring is a minimal surface, not a triage workflow
The system SHALL expose authoring as direct create/read/update operations on
individual notes, and SHALL NOT include a capture inbox, enrichment
suggestions, or bulk review — those belong to later, separate work.

#### Scenario: No capture-derived suggestions appear during authoring
- **WHEN** a note is created through the authoring surface
- **THEN** no capture record, enrichment suggestion, or dedup check is
  consulted or required

### Requirement: Origin may be stated on create, and is derived when omitted
The system SHALL accept an explicit `origin` when a note is created, and
SHALL derive it when omitted — `capture` when a `capture_id` is present,
`manual` otherwise — so that clients written before `origin` existed
continue to work unchanged. The system SHALL NOT derive `origin=import`
under any circumstances.

#### Scenario: An existing client that does not know about origin
- **WHEN** a note is created with no `origin` field and no `capture_id`
- **THEN** the note is created with `origin=manual`

#### Scenario: A note promoted from a capture, origin omitted
- **WHEN** a note is created with a `capture_id` but no `origin`
- **THEN** the note is created with `origin=capture`

#### Scenario: An import reference without an explicit origin
- **WHEN** a note is created with an `import_ref` but no `origin`
- **THEN** the request is rejected, because `import` is never inferred

#### Scenario: Explicitly stating an imported origin
- **WHEN** a note is created with `origin=import` and a valid `import_ref`
- **THEN** the note is created with both stored as given

### Requirement: The authoring list is filterable by origin
The system SHALL allow the operator-only authoring list to be filtered by
`origin`, composable with its existing status, type, part-of-speech,
grammar-rule, and text-search filters.

#### Scenario: Filtering to hand-authored notes
- **WHEN** the authoring list is requested with `origin=manual`
- **THEN** only notes with `origin=manual` are returned

#### Scenario: Combining origin with another filter
- **WHEN** the authoring list is requested with `origin=import` and
  `status=draft`
- **THEN** only notes matching both are returned

#### Scenario: An unsupported origin filter value
- **WHEN** the authoring list is requested with an `origin` value outside
  the permitted set
- **THEN** the request is rejected

#### Scenario: No origin filter given
- **WHEN** the authoring list is requested with no `origin` parameter
- **THEN** notes of every origin are returned

### Requirement: The authoring representation exposes provenance
The system SHALL include `origin` and `import_ref` in the authoring
representation of a note, so the operator-facing UI can display and filter
on them without a second lookup.

#### Scenario: Reading an imported note for authoring
- **WHEN** a note with `origin=import` is fetched via the authoring API
- **THEN** the response includes both its `origin` and its full
  `import_ref`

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

### Requirement: A note can be duplicated
The system SHALL create a duplicate of an existing note on request. The new
note SHALL:
- get a new id
- have status `draft`
- copy text, type, source language, part of speech, lemma, inflections,
  transcription, translations, examples, grammar rule, `audio_blob` and
  `audio_sel_ms`

Audio bytes are shared, not copied, since blobs are content-addressed.

The duplicate SHALL have origin `manual`, with no capture link and no import
reference, because that provenance belongs only to the original.

From a note opened from the Notes list, Duplicate SHALL open the copy and
mark it as a copy of the original.

#### Scenario: Duplicating a ready note with audio
- **GIVEN** a ready note "bil" with audio, two translations and one example
- **WHEN** the operator presses Duplicate
- **THEN** a new draft opens with the same text, audio (playable, same blob), translations and example, labelled as a copy of "bil", and the original is unchanged

#### Scenario: Duplicating a captured note
- **WHEN** a note whose origin is capture is duplicated
- **THEN** the copy's origin is manual and it has no capture link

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
