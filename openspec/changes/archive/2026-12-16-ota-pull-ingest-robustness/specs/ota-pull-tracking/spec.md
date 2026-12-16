## MODIFIED Requirements

### Requirement: The record is durable and survives log rotation
The system SHALL store observed events durably, independently of the transport
the gateway writes them to, and ingestion SHALL be idempotent so that
re-reading the same transport inserts no duplicate.

Ingestion SHALL additionally not SKIP events across a rotation. A resume point
into the transport SHALL be valid only for the same underlying file it was
recorded against; when the transport is replaced by a new file of the same
name, ingestion SHALL read the replacement from its beginning rather than from
the previous file's offset.

Idempotence and completeness are separate properties, and the dedup key
provides only the first: it prevents an event being recorded twice, and does
nothing to ensure an event is read at all.

#### Scenario: Re-reading the transport
- **WHEN** the same log content is ingested more than once
- **THEN** no event is recorded twice

#### Scenario: The transport is rotated away
- **WHEN** the gateway rotates or truncates its log
- **THEN** previously ingested events remain in the durable record

#### Scenario: The transport is rotated and the replacement grows past the old offset
- **WHEN** the gateway replaces the log with a new file of the same name, and
  that new file grows beyond the byte offset reached in the old one before
  ingestion next runs
- **THEN** the new file is read from its beginning and every event in it is
  recorded, with none skipped

#### Scenario: The ingesting service restarts
- **WHEN** the ingesting service restarts
- **THEN** it resumes without duplicating or losing already-written events

## ADDED Requirements

### Requirement: Ingestion is not on the page-render path
The system SHALL ingest observed events independently of operator page
requests. Rendering a page that displays the record SHALL read what the record
already holds, and SHALL NOT wait for the transport to be read, decompressed
or parsed.

#### Scenario: Opening a page after a restart
- **WHEN** the operator opens a page showing pull activity for the first time
  after the ingesting service restarts, with rotated compressed logs present
- **THEN** the page renders from the stored record without waiting for those
  logs to be decompressed and parsed

#### Scenario: Events still arrive without anyone looking
- **WHEN** no operator opens any page for an extended period
- **THEN** events observed during that period are still ingested, so the
  record does not depend on being viewed

#### Scenario: Ingestion failing does not break a page
- **WHEN** ingestion fails or is behind
- **THEN** pages still render from the stored record, showing what is recorded
  so far rather than erroring
