# Spec Delta

## MODIFIED Requirements

### Requirement: The pinned action bar depends on the context
The editor SHALL carry one pinned bar whose contents depend on its context.

- **Triage:** Save & mark ready, Skip, Previous, ⋯, Prefill, "Ready & next".
  On a phone Skip moves into the ⋯ tray, Save & mark ready and Prefill are
  icon-only. The ⋯ tray carries Delete (shortcut `D`), Duplicate note, Send
  to back, Save and Force prefill (`editor-panel-nav` PN6).
- **Note detail:** back to Notes, a Draft/Ready segmented control, Duplicate
  (desktop), ⋯, Prefill, Save. The ⋯ tray carries Duplicate note (phone),
  Force prefill and Delete note.
- **New note:** Prefill, "Save draft", "Save as ready". It has no ⋯ tray.

Prefill SHALL fill only fields that are empty. Force prefill SHALL overwrite
fields that already hold a value, and SHALL be labelled so that consequence
is readable before it is pressed.

#### Scenario: Triage bar
- **WHEN** the operator opens the triage belt
- **THEN** the pinned bar is Save & mark ready, Previous, ⋯, Prefill and "Ready & next", with Skip, Delete, Duplicate note, Send to back, Save and Force prefill reachable

#### Scenario: Force prefill overwrites
- **GIVEN** a note whose IPA and translations already hold values
- **WHEN** the operator chooses Force prefill from the ⋯ tray and it completes
- **THEN** those fields hold the providers' values, replacing what was there

#### Scenario: Prefill still fills only gaps
- **GIVEN** the same note
- **WHEN** the operator presses Prefill instead
- **THEN** the fields that already held values are unchanged

## ADDED Requirements

### Requirement: Paradigm labels never overflow a suggestion row
In an inflection suggestion row, a paradigm label SHALL be cut with `…` to
the width available and SHALL show its full text as a tooltip. No label
SHALL widen the sheet.

#### Scenario: A long verb label in a narrow sheet
- **WHEN** the inflections sheet for `å kaste` is open at 390 px
- **THEN** the label `perfektum partisipp flertall` ends in `…` inside the sheet and the sheet has no horizontal scroll

### Requirement: The phone bar is never covered
At phone width, after any sheet, drawer, menu, toast or on-screen keyboard
closes, every pinned-bar button SHALL be the topmost element at its own
centre point and SHALL respond to a tap.

#### Scenario: After a sheet and the keyboard
- **WHEN** at 390 px the operator opens the Senses sheet, focuses its query field, closes the keyboard and closes the sheet
- **THEN** each bar button is the element found at its centre point
