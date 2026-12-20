## ADDED Requirements

### Requirement: A requested run may carry an annotation that becomes its commit subject
The system SHALL allow a manually requested run to carry a single-line
annotation, and SHALL use that annotation as the subject of the commit that run
creates, in place of the fixed `backup <timestamp>` subject. A scheduled run,
and a requested run carrying no annotation, SHALL commit with the fixed subject
exactly as before.

The annotation SHALL be passed to git as one argument and never interpolated
into a shell command string. If the claimed annotation is empty or unusable,
the system SHALL fall back to the fixed subject rather than failing the run.

#### Scenario: A run requested with an annotation
- **WHEN** a run is requested with the annotation "userdata: restore 149
  occurrences of C30 Lexic to rotation" and that run commits
- **THEN** the commit's subject is exactly that annotation

#### Scenario: A scheduled run
- **WHEN** the schedule triggers a run that commits
- **THEN** the commit's subject is `backup <ISO timestamp>`, unchanged

#### Scenario: A run requested without an annotation
- **WHEN** a run is requested with no annotation and commits
- **THEN** the commit's subject is `backup <ISO timestamp>`, unchanged

#### Scenario: An annotation that cannot be used
- **WHEN** the claimed annotation is empty or contains nothing usable
- **THEN** the run completes normally and commits with the fixed subject

### Requirement: An annotation does not alter what a run does
The system SHALL execute a run claimed from an annotated request through the
identical path a scheduled run takes — the same dumps, exports, mirrors, commit
and push, in the same order, with no step added, skipped or altered. The
annotation SHALL affect the commit subject and nothing else.

#### Scenario: Comparing an annotated run to a scheduled run
- **WHEN** an annotated run and a scheduled run both complete
- **THEN** the files each produced and the steps each recorded are the same,
  and only the commit subject differs

#### Scenario: An annotated run that finds nothing to commit
- **WHEN** an annotated run produces no content changes
- **THEN** no commit is created, consistent with the rule that a run with no
  changes makes no commit
