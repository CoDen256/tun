# Spec Delta

## ADDED Requirements

### Requirement: Edits to an existing note are autosaved
When the navigation-save preference is autosave, the system SHALL save an
existing note's edits shortly after the operator changes it, in the note editor
and in triage, without an explicit Save. Saving SHALL NOT move the caret, close
an open panel or discard anything typed while the save was running.

#### Scenario: Pausing after an edit
- **GIVEN** the preference is autosave and a stored note is open
- **WHEN** the operator changes its headword and pauses for two seconds
- **THEN** the stored note has the new headword without Save being pressed

#### Scenario: Typing through a save
- **WHEN** the operator keeps typing while an autosave is in progress
- **THEN** the caret stays where it was, no typed character is lost, and the
  later text is saved too

#### Scenario: Manual preference
- **GIVEN** the preference is manual
- **WHEN** the operator edits a note and pauses
- **THEN** nothing is saved until an explicit Save

#### Scenario: A note that has never been saved
- **WHEN** the operator types into the new-note form and leaves it
- **THEN** no note is created

### Requirement: Leaving a note saves it, however it is left
When the preference is autosave, the system SHALL save outstanding edits when
the operator leaves a note by any in-app navigation or browser Back, and when
the page is hidden or closed. A definition still being typed SHALL be included.
A page that shows the note next SHALL show the saved content.

#### Scenario: Phone Back
- **GIVEN** the operator has just changed a translation
- **WHEN** they press the phone's Back button at once
- **THEN** the change is stored

#### Scenario: Opening another note
- **GIVEN** the operator has just edited note A
- **WHEN** they open note B from an expression list
- **THEN** A's edits are stored on A, and B is unchanged

#### Scenario: Leaving mid-definition
- **GIVEN** the operator is typing `samles seg` in a definition and has not left
  the field
- **WHEN** they press Back
- **THEN** the stored sense holds `samles seg`

#### Scenario: Returning at once
- **WHEN** the operator leaves an edited note and immediately opens it again
- **THEN** the editor shows the edited content

#### Scenario: Switching app
- **WHEN** the operator edits a note and switches to another app
- **THEN** the edit is stored

### Requirement: Autosave never changes a note's status
Autosave SHALL NOT change a note's Draft/Ready status. A status chosen in the
editor SHALL take effect only through an explicit save.

#### Scenario: Ready selected but not saved
- **GIVEN** a draft note in the note editor
- **WHEN** the operator selects Ready, edits a translation and pauses
- **THEN** the translation is stored, the stored note is still a draft, and the
  Save button still offers Save

### Requirement: Opening a note does not save it
Autosave SHALL start only once the operator has changed the note or asked for a
Prefill. Values filled by Prefill on open, or by its automatic Continue, SHALL
NOT cause a save by themselves.

#### Scenario: Looked at, not touched
- **GIVEN** Prefill on open fills three fields of a triage note
- **WHEN** the operator presses Back without changing anything
- **THEN** the stored note is unchanged

#### Scenario: Prefilled, then edited
- **GIVEN** Prefill on open fills three fields
- **WHEN** the operator corrects one of them
- **THEN** the note is saved with all three

### Requirement: Autosave reports itself only on the Save button
In the note editor the Save button SHALL read "Saving…" while an autosave runs
and "Saved" once nothing is outstanding. Triage SHALL show no indicator. A
failed autosave SHALL be reported in both, including after the note was left,
with a way to retry it.

#### Scenario: Successful autosave
- **WHEN** an autosave completes in the note editor
- **THEN** the button reads "Saved" and no message appears

#### Scenario: Failure after leaving
- **GIVEN** the network is down
- **WHEN** the operator edits a note and goes back to the list
- **THEN** a message names the note that was not saved and offers Retry, and
  Retry stores the edits once the network is back

### Requirement: Autosave does not outlive the note's content
A pending autosave SHALL NOT write to a note after that note has been deleted,
merged, replaced or moved.

#### Scenario: Replacing a ready note right after editing
- **GIVEN** an autosave is pending on a ready note
- **WHEN** the operator replaces it with a draft
- **THEN** the note holds the draft's content and stays that way

### Requirement: Long definitions and complements wrap
A definition or complement wider than its row SHALL wrap onto further lines, both
when shown and when edited, and SHALL NOT extend past the row or cover the
sense's controls. This SHALL hold at phone and desktop widths, and for a single
word longer than the row.

#### Scenario: Opening the menu of a long sense
- **GIVEN** a sense whose definition is 100 characters long, on a phone
- **WHEN** the operator opens the sense and taps ⋯
- **THEN** the sense's menu opens

#### Scenario: Editing a long definition
- **WHEN** the operator edits that definition
- **THEN** all of its text is visible on wrapped lines inside the row

#### Scenario: Short definitions
- **WHEN** a definition fits on one line
- **THEN** it looks as it did before

### Requirement: Examples reorder within their own list
The operator SHALL be able to move an example up or down within its own sense, or
within the Unsorted tray: on the phone through Move up and Move down in the
example's menu, on desktop by dragging it. Each move SHALL be one undo step.

#### Scenario: Moving up on the phone
- **GIVEN** sense ① holds examples A, B, C
- **WHEN** the operator chooses Move up on C
- **THEN** ① holds A, C, B, and Undo restores A, B, C

#### Scenario: At the ends
- **WHEN** the operator opens the menu of the first example
- **THEN** Move up is disabled, and Move down is disabled on the last one

#### Scenario: Dragging on desktop
- **GIVEN** sense ① holds examples A, B, C
- **WHEN** the operator drags A below C
- **THEN** a line shows where it will land, and ① holds B, C, A

#### Scenario: Dropped where it was
- **WHEN** the operator drops an example back in its own place
- **THEN** nothing changes and no undo step is added

#### Scenario: Moving to another sense still works
- **WHEN** the operator drags an example from ① onto ②
- **THEN** it is added to the end of ②'s examples, as before
