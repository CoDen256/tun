## ADDED Requirements

### Requirement: A scheduled run that publishes nothing is still recorded
The system SHALL record each scheduled tick that decides not to publish, so
that a scheduler which is running and finding nothing to do is distinguishable
from one that has stopped. The record SHALL state when the tick ran and why it
published nothing.

#### Scenario: A quiet night
- **WHEN** a scheduled tick finds no newly-eligible note, no changed content,
  no changed audio and no unpublished minted content
- **THEN** the run log carries an entry for that tick saying nothing changed
  and nothing was published

#### Scenario: Telling a quiet scheduler from a stopped one
- **WHEN** the operator opens the run log after several days with no publish
- **THEN** the ticks that ran are visible, so the absence of publishes reads
  as "nothing to do" rather than as a possible fault

#### Scenario: A no-op tick is not a build job
- **WHEN** a scheduled tick publishes nothing
- **THEN** it does not appear as a build with phases, content or an outcome,
  because no build occurred
