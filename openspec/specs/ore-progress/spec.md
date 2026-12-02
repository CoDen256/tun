# ore-progress Specification

## Purpose

What Øre remembers: every answered item stored server-side in the `ore` database, and the views derived from that data (accuracy on the sound map, weak contrasts, confusion, history, per-type breakdown), shared between the operator's devices.

## Requirements

### Requirement: Every answer is stored server-side

Øre SHALL store every answered item in its own database. A stored answer records:
- the exercise;
- the mode;
- the item: target word, partner or question;
- what was played (word, dialect, voice);
- what was chosen or typed, or the self-grade;
- whether it was correct;
- the time.

Skipped items (audio failures) SHALL NOT be stored. Øre is single-user: no profiles and no login screen, since the gateway's operator credential is the only gate.

#### Scenario: Persists across devices
- **WHEN** a round is finished on desktop and `/ore/` is opened on the phone
- **THEN** the phone shows that round in History and the updated accuracy on the sound map

#### Scenario: Database outage
- **WHEN** the `ore` database is unavailable and the operator opens `/ore/`
- **THEN** the page and its drills still load and play, the service reports degraded rather than healthy, and the UI shows that results are not being saved (D157)

### Requirement: Accuracy is shown where the material is

Øre SHALL show each exercise's accuracy and trend on its page. Each sound on the home charts SHALL show its **progress** (per the roll-up) for the selected dialect, or for All dialects in mixed mode. Weak sounds are still marked from accuracy, and sounds with no answers SHALL be marked unpractised.

#### Scenario: A sound becomes practised
- **WHEN** a full Match round of "y: - i:" is completed on a fresh database in Oslo
- **THEN** on home, `yː` and `iː` no longer show the unpractised outline, and their ring shows their Oslo progress

#### Scenario: Switching dialect re-tints
- **WHEN** the dialect is switched from Oslo to Bergen
- **THEN** the home rings show Bergen progress (which can differ from Oslo's)

### Requirement: The Progress page

The Progress page SHALL show:
- **By type:** accuracy and volume per exercise type (vowels, consonants, clusters, word accent, stress, intonation), plus a "Pronunciation" line built from the Record & compare self-grades (match / close / miss).
- **Weak contrasts:** pairs ranked by miss rate, each with its last ten results, what it is usually heard as, and a drill button. Filterable by vowels, consonants and prosody.
- **A confusion grid:** what was played against what was chosen.
- **History:** activity per day over 30 days, and rounds grouped by day.

The exact content and layout of each section are those of the mockup.

#### Scenario: A weak pair appears
- **WHEN** `ski` is answered as `sky` in four of five Identify items
- **THEN** `ski`/`sky` appears among the weak contrasts with "usually heard as sky", and its drill button starts a round on that pair

#### Scenario: Self-grades counted
- **WHEN** a Record & compare round is graded 6 match, 3 close and 1 miss
- **THEN** By type's Pronunciation line shows those counts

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

### Requirement: The `ore` database is part of the backup set

The `ore` database SHALL be dumped by the nightly backup like the other service databases, so results survive a lost host.

#### Scenario: Backup run
- **WHEN** a backup run completes
- **THEN** its log shows a dump line for `ore`, and the commit contains the `ore` dump
