# Spec Delta

## ADDED Requirements

### Requirement: Ready & next closes open panels
Ready & next SHALL close any open suggestion sheet and the Related drawer
before the next note is shown.

#### Scenario: Drawer open on desktop
- **WHEN** the Related drawer is open in triage on desktop and the operator presses Ready & next
- **THEN** the next note is shown with no drawer or sheet open

### Requirement: The phone moves to Sound after the gate
On a phone, when the setting "Next tab after Continue" is on for the
context, the gate's Continue (pressed, Enter, or automatic) SHALL switch the
editor from the Word tab to the Sound tab.

#### Scenario: Continue in triage
- **WHEN** at 390 px the gate is on the Word tab and the operator presses Continue
- **THEN** the Sound tab is selected

## MODIFIED Requirements

### Requirement: A note can be marked ready without leaving it
The system SHALL offer, on the triage pinned bar (`editor-panel-nav` PN6) and
in the note editor's action tray, a **Save & mark ready** action that
persists the note's current edits with `status` set to `ready` and then
**stays on that note** — the queue does not advance and no other note is
shown. It differs from the "Ready & next" verdict only in that it does not
move on (operator, 2026-11-23: "sometimes i just want to save and mark
ready, not go to the next note").

#### Scenario: Marking ready in place
- **GIVEN** a draft note under review
- **WHEN** the operator presses Save & mark ready on the triage bar
- **THEN** the note's status reads ready, its edits are persisted, and the
  same note is still on screen at the same position in the queue

#### Scenario: Still available from the editor
- **WHEN** the operator opens a draft note outside triage and chooses Save &
  mark ready from its tray
- **THEN** the note is saved as ready and the editor stays on that note
