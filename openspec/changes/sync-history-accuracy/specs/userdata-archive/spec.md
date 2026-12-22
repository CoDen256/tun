# Spec Delta

## MODIFIED Requirements

### Requirement: Fine-grained sync history is retained only briefly
The system SHALL retain the per-sync history rows for a short bounded window and
SHALL remove rows older than that window, so that the table does not grow
without bound. It SHALL keep, per account, the single newest row older than the
removal cutoff, so that the oldest sync still shown has a predecessor to be
compared with.

#### Scenario: Rows inside the window
- **WHEN** a sync occurred within the retention window
- **THEN** its history row is present and carries the full document

#### Scenario: Rows outside the window
- **WHEN** a history row is older than the retention window and is not the
  newest such row for its account
- **THEN** it is removed, and the account's state for that period is
  represented only by the archive

#### Scenario: The comparison baseline survives
- **GIVEN** an account with syncs 60, 55 and 50 hours old and one 10 hours old,
  all covered by the archive
- **WHEN** the sweep runs with a 48-hour window
- **THEN** the 60- and 55-hour rows are removed and the 50- and 10-hour rows
  remain

#### Scenario: Sweeping twice
- **WHEN** the sweep runs again with no new syncs and no row crossing the cutoff
- **THEN** it removes nothing

#### Scenario: The sweep cannot outrun the archive
- **WHEN** the sweep runs
- **THEN** it removes only rows whose period is already represented in the
  committed archive

## ADDED Requirements

### Requirement: A sync's delta is only ever measured against a real predecessor
The console SHALL compute a sync's change against the preceding stored sync,
including one older than the visible window. When no preceding row is stored,
the entry SHALL say there is nothing to compare with and SHALL NOT present the
document's totals as that sync's change.

#### Scenario: Predecessor outside the window
- **GIVEN** a 50-hour-old sync with 98 sessions and 5342 cards, and a 10-hour-old
  sync with 99 sessions and 5350 cards
- **WHEN** the operator views the sync history
- **THEN** the 10-hour-old entry reads `completedSessions 98 → 99` and
  `totalCards +8`, and the 50-hour-old sync is not listed

#### Scenario: No predecessor stored
- **GIVEN** an account whose only stored sync has 99 sessions and 5350 cards
- **WHEN** the operator views the sync history
- **THEN** the entry states there is no earlier sync to compare with, and shows
  neither `— → 99` nor `+5350`

#### Scenario: Account recreated after a deletion
- **GIVEN** a sync whose preceding row records the account's deletion
- **WHEN** the operator views the sync history
- **THEN** the sync is compared with an empty account

### Requirement: A merge count states when it is incomplete
When a recent entry names the backup commit that absorbed it, the console SHALL
state how many syncs that commit merged. If the commit's period begins before
the oldest sync that can be listed, it SHALL state the count as a minimum.

#### Scenario: Period reaches past the window
- **GIVEN** a commit whose preceding commit is older than the window, with one
  of its syncs still visible
- **WHEN** the operator opens that sync's archived detail
- **THEN** it reads "at least 1 PATCH"

#### Scenario: Period fully visible
- **GIVEN** a commit whose preceding commit is inside the window, with three
  syncs between them
- **WHEN** the operator opens one of those syncs' archived detail
- **THEN** it reads "3 PATCHes", without "at least"

### Requirement: Listing the archive reuses what is already known about a commit
The service holding the archive SHALL compute a committed version's summary at
most once while it keeps running and that version stays in its bounded memory.
Repeat listings SHALL NOT recompute summaries for versions already seen.

#### Scenario: Viewing the page twice
- **WHEN** an account's archive is listed twice with no new backup between
- **THEN** the second listing computes no version differences and returns the
  same entries

#### Scenario: One new backup
- **WHEN** one backup is committed after a listing and the archive is listed again
- **THEN** only the new version's difference is computed, and it appears in the
  listing

### Requirement: An archive failure leaves a diagnosable trace
When the archived tier cannot be listed, the console SHALL record the reason and
the elapsed time in its own log, distinguishing a timeout from an unreachable
service and from an error the service reported.

#### Scenario: The listing times out
- **WHEN** the archive service does not answer within the allowed time
- **THEN** the page shows the archived tier as timed out, and the console's log
  has a line naming the timeout and how long it waited
