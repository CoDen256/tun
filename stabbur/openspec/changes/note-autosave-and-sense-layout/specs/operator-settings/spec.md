# Spec Delta

## ADDED Requirements

### Requirement: The navigation-save preference also governs saving while editing
The same preference (`autosave`, `manual`) that governs triage's "Send to back",
"Skip" and "Go to previous" SHALL also decide whether an existing note's edits
are saved automatically while it is edited and when it is left, in triage and in
the note editor (see `note-editor`). There SHALL be no separate setting.

#### Scenario: Autosave covers the note editor
- **WHEN** the preference is `autosave`, or has never been set, and the operator
  edits a note in the note editor and leaves it
- **THEN** the edits are stored

#### Scenario: Manual covers the note editor
- **WHEN** the preference is `manual` and the operator edits a note in the note
  editor and leaves it
- **THEN** nothing is saved automatically
