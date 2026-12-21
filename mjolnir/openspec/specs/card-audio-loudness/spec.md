# card-audio-loudness

## Purpose

Defines the single operator-editable loudness rule that decides whether a
card's audio is lifted and by how much, where that lift is measured and
derived in the publish pipeline, how it is surfaced to the operator, and the
retrospective pass that can apply the rule to already-published cards.

## Requirements

### Requirement: Card audio loudness is governed by one stored rule
The system SHALL hold a single loudness rule, editable by the operator without
a process restart, consisting of a lift floor, a target loudness, a maximum
gain and a silence floor. The rule SHALL be the only thing that decides
whether a clip is lifted and by how much; no per-note or per-card loudness
override SHALL exist.

#### Scenario: Changing the rule takes effect without a restart
- **WHEN** the operator saves a different floor or target
- **THEN** the next publish measures and lifts against the new values, with no
  process restart required

#### Scenario: A clip quieter than the floor
- **WHEN** a clip's measured loudness is below the lift floor and at or above
  the silence floor
- **THEN** it is lifted toward the target, by no more than the maximum gain

#### Scenario: A clip already in range
- **WHEN** a clip's measured loudness is at or above the lift floor
- **THEN** it is written into the bundle unchanged, and no gain is applied

#### Scenario: A clip below the silence floor
- **WHEN** a clip's measured loudness is below the silence floor
- **THEN** no gain is applied and the clip is reported as too quiet to
  rescue, because amplifying it would raise noise rather than speech

#### Scenario: The target is reachable only within the gain cap
- **WHEN** reaching the target would require more than the maximum gain
- **THEN** the maximum gain is applied and the result is below the target,
  rather than the cap being exceeded

### Requirement: Loudness is measured after the clip is trimmed
The system SHALL measure a card's loudness on the bytes the card will actually
contain — after any `audio_sel_ms` trim and any format conversion — and never
on the untrimmed source recording.

#### Scenario: A trimmed clip
- **WHEN** a card's note carries an `audio_sel_ms` selection
- **THEN** the loudness that decides the lift is the loudness of the trimmed
  range, not of the whole recording

### Requirement: Lifting derives a new copy and never alters the stored recording
The system SHALL write a lifted clip as a derived copy under its own content
hash, alongside the trimmed and transcoded copies, and SHALL leave the
recording in stabbur's canonical store byte-identical.

#### Scenario: A clip is lifted
- **WHEN** a clip is lifted during a publish
- **THEN** the card's audio manifest entry references the lifted copy's hash,
  and the source blob in stabbur is unchanged and still retrievable

#### Scenario: The rule changes later
- **WHEN** the operator changes the target and republishes
- **THEN** the lift is re-derived from the untouched source, not re-applied on
  top of an already-lifted copy

### Requirement: A measurement that fails never fails the publish
The system SHALL treat an unmeasurable clip as "not lifted" and continue the
run, consistent with D-F1.

#### Scenario: A blob whose loudness cannot be measured
- **WHEN** measuring a clip fails
- **THEN** the clip ships unlifted, the run records that it could not be
  measured, and the publish completes

### Requirement: The operator can preview the rule on already-published cards
The system SHALL offer a retrospective pass that measures the audio of cards
already published and reports exactly which would change and by how much. The
pass is preview-only: the Audio page SHALL NOT offer any control that applies
the rule or publishes cards. The rule reaches cards only through the normal
publish, whose forecast and ship strips show which cards will update.

The pass SHALL report its progress while it runs. It performs real I/O — a
blob fetch and an `ffmpeg` measurement per card — over the whole corpus, so a
pass that renders nothing until it completes is indistinguishable from a dead
page and SHALL NOT be shipped.

#### Scenario: Measuring before applying
- **WHEN** the operator asks to measure existing cards
- **THEN** each card that the rule would lift is listed with its current
  loudness, the gain and the resulting loudness, and nothing has been changed

#### Scenario: The pass is visibly working while it runs
- **WHEN** the operator starts the pass over a corpus large enough to take
  longer than a second
- **THEN** the control that started it is disabled, and a determinate progress
  readout naming how many cards have been measured out of how many total
  advances while the pass runs

#### Scenario: Cards that will not change are accounted for
- **WHEN** the measurement completes
- **THEN** cards already in range and cards below the silence floor are
  reported too, distinguished from each other, so the listing accounts for
  every card rather than only the ones that would change

#### Scenario: Hearing the difference before deciding
- **WHEN** the operator plays a listed card's original and after
- **THEN** the control labelled as the original plays the recording as stored
  on stabbur, untouched by any lift, the control labelled as the result plays
  what this pass would ship, and playing either changes nothing

#### Scenario: A card already lifted can still be heard against its source
- **WHEN** the operator plays the original of a card whose audio a previous
  publish already lifted
- **THEN** the untouched stabbur recording is heard, not the lifted clip that
  is currently published

#### Scenario: No apply from the Audio page
- **WHEN** the operator views the measure results
- **THEN** no Apply or publish control is present, no card's audio changes, and
  the page says the rule takes effect with the next publish

### Requirement: The rule and the retrospective pass live on one operator page
The system SHALL present the rule and the retrospective pass on a single page
in the builder's navigation, distinct from the publish schedule.

#### Scenario: Reaching the page
- **WHEN** the operator opens the builder
- **THEN** a navigation entry leads to a page carrying both the loudness rule
  and the retrospective pass

### Requirement: A blob's measured loudness is remembered, never re-derived
The system SHALL measure a given audio blob at most once, persist the result
keyed by that blob's sha256, and reuse the stored value everywhere a
measurement of those same bytes is needed. This is sound because loudness is
a property of bytes and every blob is addressed by the sha256 of its own
bytes — the same hash can never name different audio.

A cache entry SHALL never be invalidated by the loudness rule changing: the
rule decides what to do with a measurement, it does not change the
measurement. A blob whose loudness could not be measured SHALL NOT be cached
as a value, so a transient failure does not become permanent.

#### Scenario: The second pass over an unchanged corpus
- **WHEN** the operator runs the retrospective pass twice with no publish in
  between
- **THEN** the second pass derives the same result as the first without
  running `ffmpeg` over any blob it already measured, and completes in a
  small fraction of the first pass's time

#### Scenario: The operator is told how much was reused
- **WHEN** a pass completes
- **THEN** it reports how many cards were served from stored measurements and
  how many were measured afresh

#### Scenario: Editing the rule does not discard measurements
- **WHEN** the operator changes the loudness rule and measures again
- **THEN** the stored measurements are still used, and only the decisions
  derived from them change

#### Scenario: An unmeasurable blob is retried
- **WHEN** a blob's loudness cannot be measured and the pass is run again
- **THEN** the blob is measured again rather than being permanently recorded
  as unmeasurable
