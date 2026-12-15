

## RENAMED Requirements

- FROM: `### Requirement: A ready note is merged away by refilling it`
- TO: `### Requirement: A ready note is merged away by replacing it`

## MODIFIED Requirements

### Requirement: Only a draft may be absorbed by a merge
The system SHALL permit a merge to **delete** only a note whose status is
`draft`, and SHALL enforce this on the server rather than relying on the
interface.

A `ready` note may be merged away only by **replacing**: the merge names a
`draft` note of the same type as the ready note, the ready note's content is
replaced by that draft's, and the draft is deleted. A merge that would
merge away a ready note without naming such a draft SHALL be rejected and
change nothing.

#### Scenario: A ready note absorbing a draft
- **WHEN** a `ready` note absorbs a `draft` note
- **THEN** the merge is permitted

#### Scenario: A draft absorbing a draft
- **WHEN** a `draft` note absorbs another `draft` note
- **THEN** the merge is permitted

#### Scenario: Two ready notes with a refill draft
- **WHEN** ready note "hus" takes fields from ready note "huset" and the merge names word draft "å vaske" as replace
- **THEN** the merge is permitted, no ready note is deleted, and "å vaske" is deleted

#### Scenario: Two ready notes
- **WHEN** a merge between two `ready` notes names no replacement draft
- **THEN** it is rejected and nothing changes

#### Scenario: A draft attempting to absorb a ready note
- **WHEN** a merge would merge away a `ready` note and the survivor is a draft, with no replacement draft named
- **THEN** the merge is rejected and nothing is deleted

#### Scenario: Refill draft of another type
- **WHEN** the named replacement draft's type differs from the ready note being merged away
- **THEN** the merge is rejected and nothing changes

#### Scenario: A forbidden merge requested directly
- **WHEN** a forbidden merge is requested without going through the
  interface
- **THEN** it is still rejected

### Requirement: A merge can run in either direction
For each related note, the merge sheet SHALL offer a direction switch:
- **"Into this note"**: the open note survives and absorbs the related one.
- **"This note into '<other>'"**: the related note survives and absorbs the
  open one.

The sheet SHALL show:
- which note survives and which is deleted or replaced
- the take toggles, with the merged-away note's values as previews

When the note being merged away is `draft`, the commit button SHALL name the
survivor ("Merge N fields · keep '<survivor>'"). When it is `ready`, the
replace step applies (see "A ready note is merged away by replacing it").

After a merge that removed the open note from view:
- in triage, the belt advances
- from the Notes list, the survivor opens

#### Scenario: Merging this note away
- **GIVEN** draft "bilen" is open from the Notes list and ready note "bil" is similar to it
- **WHEN** the operator picks "This note into 'bil'", takes translations, and commits
- **THEN** "bilen" is deleted, "bil" opens holding both notes' translations, and the toast names "bil" as kept

#### Scenario: A ready note cannot be merged away
- **GIVEN** the open note "huset" is ready and ready note "hus" is related
- **WHEN** the operator picks "This note into 'hus'"
- **THEN** the direction is enabled and leads to the replace step; the note is never deleted, only replaced

#### Scenario: This ready note into another note
- **GIVEN** the open note "huset" is ready and the merge partner "hus" is picked through Merge with…
- **WHEN** the operator picks "This note into 'hus'"
- **THEN** the replace step for "huset" is shown with the same-type draft picker, and the commit stays disabled until a draft is picked

### Requirement: A ready note is merged away by replacing it
When the note being merged away is `ready`, the merge sheet SHALL show a
third step stating that the note cannot be deleted because it may already
be a card on the phone, with a searchable picker listing **only drafts of
the same type** and a hint saying drafts of other types are hidden.

Picking draft C SHALL show a summary of all effects: the ready note is
rewritten with everything from C and keeps its id; C is deleted; card
progress on the phone is kept but shows the new content. The commit button
SHALL be disabled until a draft is picked, and then read
"Merge N fields into '<survivor>' · replace '<ready>' with '<draft>'".
Committing SHALL first show a confirmation listing those effects.

Committing SHALL, in one transaction:
1. apply the staged takes to the survivor, reading the ready note's values
   **before** it is replaced;
2. replace the ready note's content with the draft's — text, lemma, part of
   speech, inflections, IPA, audio and its selection, translations, examples,
   grammar rule and provenance (origin, capture, import reference) — keeping
   its id, display number, type and `ready` status;
3. hard-delete the draft (no tombstone);
4. update the modification timestamp of both the survivor and the replaced
   note.

When no same-type draft exists, the picker SHALL show an empty state
explaining that the merge cannot run, and the commit SHALL stay disabled.

#### Scenario: Refill rewrites the ready note
- **GIVEN** ready "hus", ready "huset", word draft "å vaske" with translation "to wash"
- **WHEN** the operator keeps "hus", takes translations from "huset", picks "å vaske", and confirms
- **THEN** "hus" has "huset"'s translations added, the note that was "huset" keeps its id, reads "å vaske" with translation "to wash" and is still ready, and draft "å vaske" no longer exists

#### Scenario: Commit waits for a draft
- **WHEN** the replace step is shown and no draft is picked
- **THEN** the commit button is disabled

#### Scenario: No same-type draft
- **WHEN** the note being merged away is a ready word and no word drafts exist
- **THEN** the picker shows the empty state and the commit button stays disabled

#### Scenario: A captured draft keeps its capture attached
- **GIVEN** the replacement draft was promoted from a capture
- **WHEN** the replace is committed
- **THEN** the replaced note carries that capture as its provenance and the capture is not listed as unattached

## ADDED Requirements

### Requirement: Any note can be picked as a merge partner
The Similar notes sheet SHALL end with a Merge with… entry that opens a
search over all notes, not only those surfaced as related. Picking a note
SHALL open the merge sheet for the open note and that note. Every merge rule
(direction, takes, and replacing a ready note that is merged away) SHALL apply
exactly as for a related note.

#### Scenario: Merging with a note similarity did not surface
- **GIVEN** draft `å vaske` is open and ready `å rengjøre` is not among its related notes
- **WHEN** the operator opens Merge with…, searches `rengjør` and picks `å rengjøre`
- **THEN** the merge sheet for `å vaske` and `å rengjøre` opens

### Requirement: A shared spelling makes notes related
Two notes SHALL be related when the headword or a variant of one equals the
headword or a variant of the other, and the suggestion's reason SHALL read
`spelling variant`. A shared variant SHALL NOT make notes identical.

#### Scenario: A variant matches another note
- **GIVEN** ready note `å lyve` with variant `å lyge`, and draft note `å lyge`
- **WHEN** the draft is opened
- **THEN** `å lyve` is listed as related with reason `spelling variant`, and no identical-note warning is shown
