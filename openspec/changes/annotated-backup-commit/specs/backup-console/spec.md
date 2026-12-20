## MODIFIED Requirements

### Requirement: A manual run uses the scheduled run's own code path
The system SHALL let the operator — or an authorised internal caller — trigger
one full backup run, and that run SHALL execute the same end-to-end path a
scheduled run executes, with no step added, skipped or altered.

A trigger MAY carry a single-line annotation describing why the run was asked
for. The console SHALL sanitise it to one line of bounded length with no
control characters, SHALL treat an annotation that is empty after sanitising as
no annotation, SHALL reject one that exceeds the bound with a client error, and
SHALL pass it to the scheduler as part of the run request rather than acting on
it itself.

The trigger's response SHALL identify the run it queued, so the caller can
later determine which commit that run produced.

#### Scenario: Triggering a run
- **WHEN** the operator triggers a run
- **THEN** a full run is performed — dumps, exports, mirrors, commit and push
  — identical to a scheduled run, and is recorded in run history like any
  other run

#### Scenario: The request is queued, not yet running
- **WHEN** a run has been requested but has not yet begun
- **THEN** the page reports it as queued, and does not report a run as in
  progress or complete before it has started

#### Scenario: A run already in progress
- **WHEN** a run is already in progress
- **THEN** the page does not start a second concurrent run

#### Scenario: Triggering a run with an annotation
- **WHEN** a caller triggers a run supplying an annotation
- **THEN** the run is queued, the response identifies it, and the annotation is
  carried to the scheduler

#### Scenario: An over-long or malformed annotation
- **WHEN** a caller supplies an annotation longer than the permitted bound
- **THEN** no run is queued and the caller receives a client error naming the
  limit

#### Scenario: Triggering from the page
- **WHEN** the operator uses the page's own run control
- **THEN** it behaves exactly as before, with no annotation

### Requirement: The git working tree has exactly one writer
The system SHALL ensure that only the backup service's own scheduler performs
dumps, exports, mirroring, commits and pushes. The console SHALL NOT write to
the backup repository clone. An annotation supplied with a run request SHALL
NOT change this: the console writes it only into the run request on its own
state volume, and the scheduler is what reads it and makes the commit.

#### Scenario: A console-triggered run
- **WHEN** the operator triggers a run from the console
- **THEN** the backup service performs it, and the console process makes no
  commit, push or write to the repository clone

#### Scenario: An annotated run request
- **WHEN** a run is requested with an annotation
- **THEN** the console writes only to its own state volume, and the commit
  carrying that annotation is made by the scheduler
