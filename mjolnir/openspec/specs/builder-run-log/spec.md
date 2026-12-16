# builder-run-log

## Purpose

Defines how each publish run's key checkpoints are captured and persisted
against that run's `build_job_id`, so the sequence of what happened during a
run (including a failed one) remains viewable after the run completes.

## Requirements

### Requirement: Every run's narration is captured against its build job
The system SHALL persist the run's key checkpoints (pull, assign, mint,
drain, regenerate, snapshot, publish) against that run's `build_job_id`,
viewable after the run completes.

#### Scenario: Viewing a completed run's log
- **WHEN** the operator opens a build job's detail
- **THEN** the sequence of checkpoints recorded during that run is shown, in
  the order they occurred

#### Scenario: A failed run still has a log
- **WHEN** a run fails partway through
- **THEN** every checkpoint reached before the failure is still recorded and
  visible, not discarded along with the failure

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
