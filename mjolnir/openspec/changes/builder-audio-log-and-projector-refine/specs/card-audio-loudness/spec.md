## MODIFIED Requirements

### Requirement: The operator can apply the rule to already-published cards
The system SHALL offer a retrospective pass that measures the audio of cards
already published, reports exactly which would change and by how much, and
applies nothing until the operator confirms.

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

#### Scenario: Applying
- **WHEN** the operator confirms the pass
- **THEN** exactly the listed cards are lifted, and the operator is told that
  those cards' audio will be re-downloaded by the device on its next pull

#### Scenario: Leaving without applying
- **WHEN** the operator measures but does not confirm
- **THEN** no card's audio changes

## ADDED Requirements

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
