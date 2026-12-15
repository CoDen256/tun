## ADDED Requirements

### Requirement: A saved transcription is normalized
When a note is saved with a changed transcription, stabbur SHALL store smia's
`/ipa/normalize` answer for it. When smia cannot answer, stabbur SHALL save
the value as typed, and the save SHALL succeed.

#### Scenario: Pasted IPA with delimiters
- **WHEN** the operator pastes `/ˈkɑːlv/` into Transcription and saves
- **THEN** the field shows `¹kɑːlv` after the save and `GET /api/notes/<id>` returns `transcription: "¹kɑːlv"`

#### Scenario: smia down
- **GIVEN** smia is stopped
- **WHEN** the operator saves a note with transcription `/ˈkɑːlv/`
- **THEN** the save succeeds and the stored value is `/ˈkɑːlv/`

### Requirement: Alternative spellings are edited as blocks under the paradigm
The Word zone SHALL offer optional Alternative spelling blocks below the main
paradigm. Each block SHALL have its own headword, its own suggest action
filling its own paradigm, a remove action, and a Make primary action that
exchanges its headword and paradigm with the main ones. The spellings smia
reported and not yet used SHALL be offered as chips that add a block.

#### Scenario: Pick a smia spelling
- **GIVEN** word note `å lyve`, whose ordbokene answer reported `juge`, `ljuge`, `lyge`
- **WHEN** the operator taps the chip `lyge`
- **THEN** an Alternative spelling block reads `å lyge` with paradigm `lyger`, `løy`, `har løyet`, and the chip `lyge` is gone

#### Scenario: Make primary
- **WHEN** the operator uses Make primary on `å lyge`
- **THEN** Headword reads `å lyge` with its paradigm, the block reads `å lyve` with its paradigm, and IPA and audio are unchanged

### Requirement: Deleting a ready note replaces it
Delete on a `ready` note SHALL open a Replace sheet instead of deleting. The
sheet SHALL list only drafts of the note's type, searchable. Committing SHALL
overwrite the ready note's content with the picked draft's (keeping its id,
display number, type and `ready` status, as the merge replace step does), and
SHALL delete the draft. The commit SHALL be disabled until a draft is picked.
With no same-type draft it SHALL show an empty state and stay disabled.
Deleting a draft SHALL behave as before.

#### Scenario: Replace a ready word
- **GIVEN** ready word `å ta farvel` and word draft `å skylle`
- **WHEN** the operator uses Delete note, picks `å skylle`, and confirms Replace
- **THEN** the note with `å ta farvel`'s id now reads `å skylle` and is ready, and draft `å skylle` no longer exists

### Requirement: Changing a ready note's type moves its content
Picking another type on a `ready` note SHALL open a Move sheet instead of
switching in place. Committing SHALL, in one transaction, create a new
`draft` note of the chosen type holding the ready note's current content
(unsaved edits included), replace the ready note's content from a same-type
draft the operator picked, and delete that draft. The ready note SHALL keep
its id, type and status. The new draft SHALL then open. A `draft` note's
type SHALL still switch in place.

#### Scenario: Ready word to expression
- **GIVEN** ready word `å ta farvel` with sense `sich verabschieden` (complement `(med noen/noe)`) and word draft `å skylle`
- **WHEN** the operator picks type expression, picks `å skylle` and confirms
- **THEN** a new draft expression `å ta farvel` holding that sense is open, the note with the original id reads `å skylle` and is a ready word, and draft `å skylle` no longer exists
