## ADDED Requirements

### Requirement: An occurrence whose audio changed is marked distinctly from one whose card text changed
The system SHALL mark, on the strip, an occurrence whose card audio this
publish rewrites, using a marker visually distinct from the existing
content-rewritten marker, so that an occurrence whose audio changed while its
card text did not is identifiable without opening its detail view.

#### Scenario: Audio changed but card text did not
- **WHEN** this publish lifts an occurrence's card audio and regenerates its
  card content to exactly what is already stored
- **THEN** the cell carries the audio marker and not the content-rewritten
  marker

#### Scenario: Both changed
- **WHEN** this publish both rewrites an occurrence's card content and lifts
  its audio
- **THEN** the cell carries both markers, each still distinguishable

#### Scenario: Neither changed
- **WHEN** this publish changes neither
- **THEN** the cell carries neither marker

### Requirement: The detail view reports a card's audio loudness
The system SHALL report, in an occurrence's detail view, the loudness of the
card's audio and whether the rule lifted it, including the gain applied when
it did.

#### Scenario: Inspecting an occurrence whose audio was lifted
- **WHEN** the operator opens the detail view of an occurrence whose audio
  this publish lifted
- **THEN** the view states the loudness before and after and the gain applied,
  and says the clip's file changed so the device will re-download it

#### Scenario: Inspecting an occurrence whose audio was left alone
- **WHEN** the operator opens the detail view of an occurrence whose audio the
  rule did not lift
- **THEN** the view states the clip's measured loudness and that it was left
  unchanged

#### Scenario: An occurrence with no audio
- **WHEN** the occurrence's card carries no audio
- **THEN** the view reports no loudness rather than a placeholder value
