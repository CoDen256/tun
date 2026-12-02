# Spec Delta

## ADDED Requirements

### Requirement: Dialect switcher

The top bar SHALL show the current dialect and its overall %. It SHALL open a menu with "All dialects" plus the 8 dialects, each with its %. Choosing an entry SHALL switch the whole app (home, exercise pages, Progress) to that dialect's progress and take selection. "All dialects" is the mixed-speakers mode, and the Settings switch and the menu stay in sync.

#### Scenario: Switch
- **WHEN** the operator picks Bergen in the top-bar menu
- **THEN** the pill shows Bergen and its %, Settings shows Bergen selected, and the next drill plays Bergen takes

### Requirement: Pair progress on the exercise page

Each pair row SHALL show one cell per counted mode: a 3-step streak, then ✓ when done. In All dialects, the row shows how many dialects each mode is done in, plus an 8-segment dialect strip (filled per %, solid when done, hatched N/A). A pair with no recordings in the current dialect SHALL fade and show N/A.

Tapping a pair opens its detail:
- in one dialect, each mode's recent answers and n/3;
- in All dialects, a modes × dialects matrix.

The row SHALL offer "Clear progress" (⋯, or long-press on phone), with a confirmation, then a toast offering Undo.

#### Scenario: Clear with confirmation
- **WHEN** the operator chooses Clear progress on ski/sky and confirms
- **THEN** the row's cells empty, a toast with Undo appears, and pressing Undo restores them

### Requirement: Match comes before Identify

Wherever modes are listed (exercise mode cards, pair cells, pair detail, number keys), Match SHALL come before Identify.

#### Scenario: Keys
- **WHEN** a contrast exercise page is open and key 1 is pressed
- **THEN** a Match round starts

### Requirement: Mixed rounds draw unfinished pair × dialect cells

In All dialects mode, a round SHALL be drawn from every unfinished (pair × dialect) cell of the chosen exercise and mode, up to 3× the round length. A cell is unfinished when it is not done and has recordings. The round SHALL show that it is mixed and its size. Each answer counts only for the dialect played. The summary SHALL list the cells that became done in the round and how many are left.

#### Scenario: Longer, varied round
- **WHEN** a mixed Match round is started on "y: - i:" with round length 10 and no progress
- **THEN** the round has 30 items (not 10), covering all 10 of the exercise's pairs and at least 3 dialects (a contrast exercise holds 10 pairs; the extra variety is pair × dialect)

#### Scenario: Only unfinished cells
- **WHEN** ski/sky Match is done in every dialect that has recordings
- **THEN** a mixed Match round on that exercise contains no ski/sky item
