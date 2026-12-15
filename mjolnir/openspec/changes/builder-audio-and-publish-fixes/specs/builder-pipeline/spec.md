## MODIFIED Requirements

### Requirement: Publishing triggers on a schedule and on demand
The system SHALL run the full pipeline automatically on a recurring schedule,
and SHALL additionally run it immediately on an explicit operator request,
with both paths subject to the same eligibility rules (no floor — D91).

A scheduled run SHALL publish only when the run would actually change what the
device receives: when a deck has a newly-eligible note, when regenerating an
already-minted card produces content differing from what is stored, when a
card's audio would resolve to a different hash than the one last published, or
when minted content exists that was never successfully published. A scheduled
run that finds none of these SHALL NOT publish.

"Nothing new" alone is NOT the skip condition. An earlier run's mint may have
succeeded while its publish step failed; that state MUST still be retried, and
is covered by the unpublished-minted-content trigger above.

#### Scenario: Scheduled run with no eligible notes anywhere and nothing ever minted
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  and no note has ever been minted
- **THEN** no build_jobs row is created and no publish occurs

#### Scenario: Scheduled run with nothing new and nothing changed
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  every already-minted card regenerates to the content already stored, every
  card's audio resolves to the hash already published, and the last publish
  succeeded
- **THEN** no publish occurs and no new bundle is produced

#### Scenario: Scheduled run with nothing new but a note edited since the last publish (D103)
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  but regenerating an already-minted card produces content differing from
  what is stored
- **THEN** a build job runs and a publish is attempted, because the device
  would otherwise keep content the authoring system has superseded

#### Scenario: Scheduled run after a mint whose publish failed (D103)
- **WHEN** the scheduled run executes, no deck has any newly-eligible note,
  and a previous run minted content that no publish has yet shipped
- **THEN** a build job runs and a publish is attempted — "nothing new" is not
  treated as "nothing to do," since an earlier run's mint may have succeeded
  while its publish step failed, and no later run may otherwise ever retry
  completing it

#### Scenario: Scheduled run after the loudness rule changed
- **WHEN** the loudness rule has changed such that a published card's audio
  would now resolve to a different hash
- **THEN** a build job runs and a publish is attempted

#### Scenario: Operator requests an immediate publish
- **WHEN** the operator triggers a publish from the UI
- **THEN** the pipeline runs immediately, independent of the schedule and
  independent of whether anything changed

### Requirement: Audio manifest entries respect a note's trim selection
The system SHALL produce a card's audio manifest entry from the bytes
selected by `audio_sel_ms` when present, rather than the full original blob,
and SHALL leave the original blob in stabbur's canonical store untouched.

The entry SHALL additionally reflect the loudness rule: after trimming and any
format conversion, a clip the rule selects is lifted, and the entry references
the lifted copy. The original blob remains untouched by this as well.

#### Scenario: A note with a trim selection
- **WHEN** a card's source note has `audio_sel_ms` set to a sub-range of its
  `audio_blob`
- **THEN** the audio manifest entry for that card references bytes trimmed
  to that range, and the original untrimmed blob remains available and
  unmodified

#### Scenario: A note with no trim selection
- **WHEN** a card's source note has `audio_sel_ms` null
- **THEN** the audio manifest entry references the original blob unchanged,
  unless the loudness rule lifts it, in which case it references the lifted
  copy

#### Scenario: A trimmed clip that the loudness rule lifts
- **WHEN** a card's clip is trimmed and the trimmed result is quieter than
  the lift floor
- **THEN** the manifest entry references a copy that was trimmed first and
  lifted second, and the untrimmed original is unmodified

## ADDED Requirements

### Requirement: A blob whose duration cannot be probed never fails the publish
The system SHALL tolerate failure of every probe it runs over a bundle's audio,
including the duration probe, and SHALL continue the run with that clip shipped
as best it can be rather than aborting (D-F1).

#### Scenario: A blob the duration probe cannot read
- **WHEN** probing a clip's duration fails
- **THEN** the publish continues, that clip is shipped without the clamp the
  duration would have provided, and every other note in the run is unaffected

#### Scenario: One bad blob among many
- **WHEN** exactly one clip in a bundle is unreadable and the rest are fine
- **THEN** the publish completes and mints every other card
