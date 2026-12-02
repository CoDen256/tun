# Spec Delta

## MODIFIED Requirements

### Requirement: Mixed rounds draw unfinished pair × dialect cells

In All dialects mode, a round SHALL be drawn from every unfinished (pair × dialect) cell of the chosen exercise and mode, up to 3× the round length. A cell is unfinished when it is not done and has recordings. A random sample of the Match trials SHALL be **cross-dialect**: the target take comes from the cell's dialect and the two reference words are played in a different dialect that has recordings of both. The full dialect × dialect product SHALL NOT be generated. The round SHALL show that it is mixed and its size. Each answer counts only for the dialect of the target take; a wrong answer counts for nothing. The summary SHALL list the cells that became done in the round and how many are left.

#### Scenario: Longer, varied round
- **WHEN** a mixed Match round is started on "y: - i:" with round length 10 and no progress
- **THEN** the round has 30 items, covering all 10 of the exercise's pairs and at least 3 dialects

#### Scenario: Cross-dialect trial
- **WHEN** a mixed Match round is played on an exercise recorded in several dialects
- **THEN** some trials have reference words in a dialect other than the target's, the answer row stores both dialects, and only the target dialect's cell changes

#### Scenario: Only the target's dialect is credited
- **WHEN** a cross trial with a Bergen target and Oslo references is answered correctly
- **THEN** the Bergen cell of that pair gains one in its streak and the Oslo cell is unchanged

#### Scenario: Only unfinished cells
- **WHEN** ski/sky Match is done in every dialect that has recordings
- **THEN** a mixed Match round on that exercise contains no ski/sky item

## ADDED Requirements

### Requirement: The round result line fits the screen

The result line of a finished round (one box per item) SHALL never be wider than the screen, for any round length, on a phone width and on desktop. When the boxes get too small to hold their numbers, the numbers SHALL be hidden.

#### Scenario: A 30-item round on a phone
- **WHEN** a mixed round of 30 items is finished on a 390 px wide screen
- **THEN** the page has no horizontal scroll or shift, and the result line spans exactly the content width
