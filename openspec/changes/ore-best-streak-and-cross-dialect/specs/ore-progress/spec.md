# Spec Delta

## MODIFIED Requirements

### Requirement: Progress is mastery per cell, per dialect

A cell SHALL be the combination (pair, mode, dialect). A cell's **streak** is the longest run of consecutive correct answers in it, made after the pair's last reset, capped at 3. A miss does not lower it: the streak only ever rises, until the pair is reset. A cell is **done** when its streak is 3. An answer counts only for the dialect whose take was the target (the audio being identified).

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
- **THEN** the cell does NOT reset: it still shows ✓ (superseded — a miss no longer resets a streak)

#### Scenario: Streak builds
- **WHEN** ski/sky is answered correctly 2 times in a row in Match with Bergen takes
- **THEN** the Match cell of ski/sky for Bergen shows 2 of 3, and the Oslo Match cell is unchanged

#### Scenario: A miss does not lower it
- **WHEN** after those 2, the next three Bergen Match answers on ski/sky are wrong
- **THEN** that cell still shows 2 of 3

#### Scenario: Done stays done
- **WHEN** a cell reached 3 of 3 and a later answer is wrong
- **THEN** the cell still shows ✓

### Requirement: Progress rolls up from cells to pairs, sounds and types

- A cell SHALL contribute its streak ÷ 3 (a fraction from 0 to 1).
- **Pair %** in a dialect SHALL be the mean of its counted modes' fractions.
- **Exercise %** and **type %** in a dialect SHALL be the mean pair fraction, over the pairs that have recordings in that dialect.
- **A sound's %** in a dialect SHALL be the mean pair fraction over every pair the sound occurs in, across all exercises, positions and lessons.
- **All dialects %** of a pair, sound, exercise or type SHALL be the mean over the dialects that have recordings for it.

Every level SHALL be an exact fraction, rounded once (half up) for display; 100% SHALL be shown only when every cell underneath is done, otherwise at most 99%. A dialect without recordings SHALL be N/A: excluded from averages, never shown as 0.

#### Scenario: Pair roll-up
- **WHEN** Match and Identify are done for ski/sky in Oslo and Write it is not
- **THEN** ski/sky shows 67% in Oslo

#### Scenario: N/A is not missing
- **WHEN** a cluster pair (Oslo-only) is 100% in Oslo
- **THEN** its All dialects % is 100%, and the other 7 dialects show N/A

#### Scenario: Pair roll-up with partial credit
- **WHEN** ski/sky in Oslo has Match 3 of 3, Identify 2 of 3 and Write it 0 of 3
- **THEN** ski/sky shows 56% in Oslo

#### Scenario: Progress never drops
- **WHEN** a pair shows 56% and the next answers are all wrong
- **THEN** it still shows 56%

#### Scenario: A reset zeroes best and undo restores it
- **WHEN** that pair is cleared, and then Undo is pressed
- **THEN** it shows 0% after the clear and 56% after Undo
