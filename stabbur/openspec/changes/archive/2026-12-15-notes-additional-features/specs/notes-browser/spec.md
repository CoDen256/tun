## ADDED Requirements

### Requirement: A date-range bound can be typed without the filter closing
The Created and Updated date-range fields, in the notes list and in the
queue editor's filter sheet, SHALL accept a date typed segment by segment
and a date picked from the calendar control. Neither SHALL close the filter
popover or move focus out of the field being edited. The list SHALL apply
the bound once the date is complete.

#### Scenario: Typing a From date
- **GIVEN** the Created filter popover is open
- **WHEN** the operator clicks the month segment of From and types `12`, `01`, `2026`
- **THEN** the popover is still open, From reads 2026-12-01 with focus still in it, and the list shows only notes created on or after 1 Dec 2026

#### Scenario: Outside click still closes
- **WHEN** the operator clicks outside the open popover
- **THEN** it closes
