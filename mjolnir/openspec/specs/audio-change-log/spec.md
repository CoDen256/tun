# audio-change-log

## Purpose

An append-only record of every publish that lifted a card's audio under the loudness rule, and the operator's page for reading and auditioning it.

## Requirements

### Requirement: Every published loudness lift is recorded permanently
The system SHALL append a record each time a publish changes a card's
published audio **because the loudness rule lifted it**. The record is
append-only: a later lift of the same card SHALL add an entry, never replace
the earlier one.

Each entry SHALL carry enough to answer "what did the rule do to this card,
and when" without re-deriving anything: the card, the build that published
it, the moment it happened, the loudness before, the gain applied, the
loudness after, the hash of the untouched source recording, and the hash of
the clip that was published.

A publish that changes a card's published audio for any other reason — the
card gaining audio for the first time, or the operator re-trimming the note's
selection on stabbur — SHALL NOT produce an entry. The log answers one
question only, and entries that are not lifts would drown it.

#### Scenario: A publish lifts a card
- **WHEN** a publish lifts a card's clip under the loudness rule
- **THEN** one entry is recorded for that card naming that build, its before
  and after loudness, and the gain applied

#### Scenario: The same card is lifted again later
- **WHEN** a later publish lifts the same card again, to a different result
- **THEN** a second entry is recorded and the first entry is still present
  and unchanged

#### Scenario: A first-time audio publish is not a lift
- **WHEN** a card is published with audio for the first time and the rule
  leaves it untouched
- **THEN** no entry is recorded

#### Scenario: A re-trim is not a lift
- **WHEN** a publish changes a card's published audio only because the note's
  trim selection changed on stabbur
- **THEN** no entry is recorded

#### Scenario: A failed publish records nothing
- **WHEN** a publish fails before completing
- **THEN** no entry is recorded for any card it would have lifted

### Requirement: The operator can read and audition the lift history
The system SHALL present the record on the builder's Audio page, below the
rule and the retrospective pass, grouped by build with the most recent build
first. Each build's group SHALL name the build, when it ran, and how many
cards it lifted; each entry beneath it SHALL name the card, enough of the
note's text to recognise it, and its before/gain/after loudness.

Each entry SHALL offer playback of both the untouched source recording and
the clip that build actually published, so a lift can be judged by ear after
the fact. Playback SHALL change nothing.

#### Scenario: Reading the log
- **WHEN** the operator opens the Audio page after a publish that lifted
  cards
- **THEN** that build appears at the top of the log, naming its card count,
  with one row per lifted card beneath it

#### Scenario: Hearing a past lift
- **WHEN** the operator plays an entry's original and published clips
- **THEN** both are audible and differ by the gain the entry reports, and no
  stored audio or database row changes

#### Scenario: Several builds
- **WHEN** more than one publish has lifted cards
- **THEN** each build is its own group, ordered most recent first

#### Scenario: The log starts empty
- **WHEN** the operator opens the Audio page before any publish has lifted a
  card since the log began
- **THEN** the panel explains that nothing has been lifted yet rather than
  showing an empty table, and points at the retrospective pass above as the
  way to hear any card against its original

#### Scenario: Past lifts are not invented
- **WHEN** cards were lifted by publishes that ran before this log existed
- **THEN** no entries are fabricated for them from the current card state
