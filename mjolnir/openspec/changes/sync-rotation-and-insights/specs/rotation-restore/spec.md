## ADDED Requirements

### Requirement: Archived occurrences can be selected and returned to rotation
The system SHALL let the operator select archived occurrences on the account
progress page and return them to rotation in one action, and SHALL apply the
change only to occurrences whose `Stage` is not `3`.

#### Scenario: Restoring a deck's archived occurrences
- **WHEN** the operator filters the progress table to one deck and the state
  "retired at ceiling", selects the matching occurrences and confirms the
  restore
- **THEN** every matching occurrence is in rotation afterwards, and the table
  under the same filter reports no remaining matches

#### Scenario: A card with both archived and live occurrences
- **WHEN** a selected card holds one occurrence at `Stage 3` and others that
  are archived
- **THEN** only the archived occurrences are rewritten, and the `Stage 3`
  occurrence's `CF`, `Time` and counters are unchanged byte for byte

### Requirement: The restore writes exactly three fields per occurrence
The system SHALL, for each restored occurrence, set `Stage` to `3`, remove the
`Park` key, and set `AutoParkHit` to `1`; and SHALL leave `CF`, `Time`, `Tag`,
`AutoTagHit`, `numberOfReschedulings`, `D`, `DECK_ID`, `A`, `language`, `Type`,
`Graduated` and `Postponed` unchanged.

`AutoParkHit` is `1` so that the next review survived at the deck's interval
ceiling retires the occurrence again, which is the operator's stated intent —
the last state before archival. `Park` is removed rather than set to `false`
because an occurrence that has never been archived carries no `Park` key.

#### Scenario: Inspecting a restored occurrence
- **WHEN** the operator opens the raw document after a restore and finds a
  restored occurrence
- **THEN** it reads `Stage: 3` and `AutoParkHit: 1`, has no `Park` key, and
  every other field holds the value it held before the restore

### Requirement: Document-level counters are recomputed with the device's own formula
The system SHALL recompute the document-level `archivedCards` and
`inProgressCards` values in the same write as the restore, counting archived
occurrences as those whose `Park` is truthy, which is the formula the device
itself uses.

#### Scenario: Counters after a restore
- **WHEN** N occurrences are restored
- **THEN** `archivedCards` has decreased by exactly N, `inProgressCards` has
  increased by exactly N, and both agree with a direct count over `totalCards`

### Requirement: The restore is confirmed against an explicit, verified row count
The system SHALL show, before writing anything, the number of occurrences that
will change, the field-by-field rewrite that will be applied, and the resulting
distribution of due dates; and SHALL carry the confirmed count with the request
and refuse the restore if the set it resolves at write time does not match.

#### Scenario: Confirming a restore
- **WHEN** the operator triggers the restore
- **THEN** a confirmation step shows the affected count, each field's before
  and after value, the fields that will not change, and how many of the
  restored occurrences are already due versus falling due later

#### Scenario: The selected set changed before the write
- **WHEN** the number of occurrences matching the submitted filter at write
  time differs from the count the operator confirmed
- **THEN** nothing is written, and the operator is told the set changed

#### Scenario: Cancelling
- **WHEN** the operator cancels at the confirmation step
- **THEN** the account document is unchanged and no restore is recorded

### Requirement: Selection is carried as a filter, not as a list of row ids
The system SHALL express a selection that spans more than one page of the
progress table as the table's own filter plus a row count, and SHALL offer the
operator an explicit choice between the rows on the current page and every row
matching the filter.

#### Scenario: Selecting beyond the current page
- **WHEN** the operator uses the table's select-all control while the filter
  matches more rows than the page shows
- **THEN** the page offers to select every matching row, states how many that
  is, and shows which of the two selections is active

### Requirement: Restores are recorded and shown
The system SHALL record each restore durably — when it ran, the account, the
filter that selected the set, the number of occurrences, the states they were
restored from, and the backup commit that captured it — and SHALL show those
records on the account progress page. The record SHALL NOT depend on
`userdata_history`, which is swept to a rolling window.

#### Scenario: Viewing past restores
- **WHEN** the operator opens the account progress page after a restore
- **THEN** a panel lists that restore with its date, deck, occurrence count and
  originating state

#### Scenario: A restore older than the history retention window
- **WHEN** a restore ran more than the `userdata_history` retention window ago
- **THEN** it still appears in the restore records

### Requirement: A restore produces a distinguishable backup commit
The system SHALL request an immediate backup run when a restore succeeds, and
SHALL pass an annotation naming the operation so the resulting commit is
distinguishable in the backup repository from a scheduled run. The system SHALL
NOT write the backup repository itself.

#### Scenario: A restore's commit
- **WHEN** a restore completes and the backup run finishes
- **THEN** the backup repository holds a commit whose subject names the restore,
  the deck and the occurrence count, and the restore record shows that commit's
  sha

#### Scenario: The backup service is unreachable
- **WHEN** the run cannot be requested or the run fails
- **THEN** the restore remains applied, the page reports the restore as not yet
  committed, and no error page is shown

### Requirement: The restore changes nothing on the device plane
The system SHALL apply a restore only to the stored account document, and SHALL
NOT modify the device-facing sync service, its routes, its responses, or the
on-device application. The operator SHALL be told that the phone adopts the
restore through its existing manual pull.

#### Scenario: After a restore
- **WHEN** a restore completes
- **THEN** the page states that the phone must pull cloud progress to receive
  it, and the device-facing endpoints behave exactly as they did before
