# Spec Delta

## ADDED Requirements

### Requirement: A Path tab lists the next steps of a curriculum

Øre SHALL have a Path tab showing the next 10 steps for the selected dialect, or for All dialects when it is selected. A step SHALL be an exercise, a mode and a level (1/3, 2/3, 3/3), and Record & compare as the last step of an exercise. Each row SHALL show the exercise, the mode, the target level and how many of the exercise's word pairs have reached it, and a Start button. Any row may be started.

#### Scenario: The list
- **WHEN** the Path tab is opened with Oslo selected and no progress
- **THEN** it shows 10 steps starting with Match at 1/3 of the first exercises of different types, each with a Start button

#### Scenario: Per dialect
- **WHEN** Bergen is selected
- **THEN** the list contains only exercises that have recordings in Bergen, and a Bergen step is done only by Bergen progress

### Requirement: The list is a pure function of progress and stays in order

The list SHALL be computed on request from current progress only, with no stored queue. It SHALL be the first 10 not-yet-done steps of one fixed order for that dialect. A step is done when every word pair of the exercise recorded in the dialect has reached the level in that mode.

#### Scenario: Following the list never reshuffles it
- **WHEN** the operator completes step 1
- **THEN** the new list is the former steps 2–10 in the same order, followed by one new step

#### Scenario: A failed step stays
- **WHEN** a lesson ends without the step's level reached
- **THEN** the step is still first, with an updated pair count

#### Scenario: Out-of-order work
- **WHEN** the operator does a lesson that completes the former step 5 by themselves
- **THEN** that step disappears from the list and the others keep their relative order

### Requirement: The order mixes types and spaces repeats

Steps SHALL alternate between exercise types (vowels, consonants, word accent, stress, clusters, intonation) and, within an exercise, SHALL go Match, Identify, Write it (and Tone sketch where counted) at 1/3, then again at 2/3, then 3/3. A follow-up step of an exercise SHALL NOT come directly after its predecessor; several steps of other exercises SHALL lie between. A mode's step SHALL NOT appear before its predecessor mode has reached that level. Record & compare SHALL be the last step of an exercise, after it is 3/3 in every counted mode.

#### Scenario: Interleaving
- **WHEN** the list is read from the top on a fresh start
- **THEN** it reads like: Match y: – i:, Match p – b, Match (another type) …, and Identify y: – i: only several steps later

#### Scenario: Unlocking
- **WHEN** Match at 1/3 of an exercise is not yet done
- **THEN** its Identify 1/3 step appears later in the list than every unmet Match 1/3 step of that exercise, and starting it is still allowed

### Requirement: Next-up banner

The home page SHALL show a Next up banner with the first step of the current list and a Start button, and it SHALL always equal the first row of the Path tab.

#### Scenario: Banner matches
- **WHEN** the Path tab's first row is Identify · y: – i: · 1/3
- **THEN** the home banner shows the same step

### Requirement: All dialects has its own line

With All dialects selected, the list SHALL cover every exercise recorded in any dialect, each step SHALL run as a mixed round, and a step is done when all recorded dialects have reached the level.

#### Scenario: Mixed step
- **WHEN** a step is started in All dialects
- **THEN** the round is a mixed round restricted to that exercise's pair × dialect cells below the level
