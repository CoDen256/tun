# Spec Delta

## ADDED Requirements

### Requirement: Progress is mastery per cell, per dialect

A cell SHALL be the combination (pair, mode, dialect). A cell is done when the most recent 3 answers in it, made after the pair's last reset, are all correct. An answer counts only for the dialect whose take was actually played.

The counted modes are:
- Match, Identify and Write it, for every pair;
- Tone sketch, additionally, on word-accent and stress pairs;
- for an intonation trial group, Focus and Which question?.

Record & compare answers SHALL NOT count toward progress; they make up the separate Pronunciation score.

#### Scenario: Three in a row
- **WHEN** ski/sky is answered correctly 3 times in Match with Bergen takes
- **THEN** the Match cell of ski/sky for Bergen shows ✓, and the Oslo Match cell is unchanged

#### Scenario: A miss resets
- **WHEN** after those 3, a fourth Bergen Match answer on ski/sky is wrong
- **THEN** that cell is no longer done and shows a streak of 0 of 3

### Requirement: Progress rolls up from cells to pairs, sounds and types

- **Pair %** in a dialect SHALL be the share of the pair's counted modes that are done.
- **Exercise %** and **type %** in a dialect SHALL be the average pair %, over the pairs that have recordings in that dialect.
- **A sound's %** in a dialect SHALL be the average pair % over every pair the sound occurs in, across all exercises, positions and lessons.
- **All dialects %** of a pair, sound, exercise or type SHALL be the average of its per-dialect % over the dialects that have recordings for it.

A dialect without recordings SHALL be N/A: excluded from averages, and never shown or counted as 0.

#### Scenario: Pair roll-up
- **WHEN** Match and Identify are done for ski/sky in Oslo and Write it is not
- **THEN** ski/sky shows 67% in Oslo

#### Scenario: N/A is not missing
- **WHEN** a cluster pair (Oslo-only) is 100% in Oslo
- **THEN** its All dialects % is 100%, and the other 7 dialects show N/A

### Requirement: A pair's progress can be reset and the reset undone

Øre SHALL let the operator reset a pair's progress across all dialects and modes. A reset SHALL NOT delete answers: History, accuracy and backups keep them, and progress counts only answers made after the reset. The last reset SHALL be undoable, restoring the earlier progress.

#### Scenario: Reset and undo
- **WHEN** ski/sky is at 33% in All dialects and is cleared
- **THEN** it shows 0%, the answers table still has the same number of rows, and Undo brings it back to 33%

### Requirement: The Progress page has a By dialect view

The Progress page SHALL add a By dialect view:
- a dialect × type matrix of %, with a total column and an All row; choosing a dialect switches to it;
- a sound roll-up showing a sound's %, its pairs ranked by %, and a selected pair's modes × dialects matrix.

The existing views stay.

#### Scenario: Matrix follows answers
- **WHEN** a vowel-contrast pair is finished in Stavanger
- **THEN** the Stavanger × vowels cell rises, and no other dialect's cells change

## MODIFIED Requirements

### Requirement: Accuracy is shown where the material is

Øre SHALL show each exercise's accuracy and trend on its page. Each sound on the home charts SHALL show its **progress** (per the roll-up) for the selected dialect, or for All dialects in mixed mode. Weak sounds are still marked from accuracy, and sounds with no answers SHALL be marked unpractised.

#### Scenario: A sound becomes practised
- **WHEN** a full Match round of "y: - i:" is completed on a fresh database in Oslo
- **THEN** on home, `yː` and `iː` no longer show the unpractised outline, and their ring shows their Oslo progress

#### Scenario: Switching dialect re-tints
- **WHEN** the dialect is switched from Oslo to Bergen
- **THEN** the home rings show Bergen progress (which can differ from Oslo's)
