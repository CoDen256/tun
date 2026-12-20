## MODIFIED Requirements

### Requirement: A read-only operator page for progress
The system SHALL provide an operator-facing `hub` page showing an account's
progress, which reads `userdata`, `userdata_history`, `card_content`, and the
currently published bundle, and which offers **exactly one** action that
modifies an account: returning archived occurrences to rotation (see the
`rotation-restore` capability). No other control on the page SHALL modify an
account, a deck, or any published artefact.

Note (D126): this requirement originally also covered a device's OTA/audio
state, read from a `device_state` table keyed by a separate, locally-
generated device id. That table and its data never actually populated in
production (the device side never sent the fields it needed) and was
removed entirely rather than finished — see `tun/docs/07-decisions.md`
D126. The page today is account-only: one selector (`uid`), no device
concept.

Note: until this change the page had no write actions at all. The guarantee is
narrowed rather than dropped — the restore is confirmed before it writes, it is
recorded, and it is the only exception.

#### Scenario: Viewing the page
- **WHEN** the operator opens the page
- **THEN** they see the currently-selected account's progress, and the only
  control that can modify it is the restore action, which does nothing until
  explicitly confirmed

#### Scenario: Reading the published bundle
- **WHEN** the page resolves card content from the published bundle
- **THEN** it only reads that bundle, never writes to it or triggers a publish

#### Scenario: Any control other than the restore
- **WHEN** the operator uses any filter, sort, pager or expander on the page
- **THEN** the account document is unchanged

### Requirement: Stored documents are fetched on demand, not inlined
The system SHALL NOT embed the full stored `userdata` document, or the full
document of any `userdata_history` entry, in the page's own response, and
SHALL instead make each available through a separate read-only request.

When a document is displayed, the system SHALL render its document-level
scalar fields immediately and SHALL NOT render a large array in full by
default: each such array SHALL appear as a collapsed node labelled with its
length, whose contents are loaded only when the operator expands it. A link
that downloads the complete document as a file SHALL always be available.

#### Scenario: Viewing the page for an account with a large document
- **WHEN** the operator opens the page for an account whose document is
  megabytes in size
- **THEN** the response contains no copy of that document, and the page's size
  is independent of the number of history entries shown

#### Scenario: Expanding a history entry's raw document
- **WHEN** the operator expands a history entry's raw document
- **THEN** that entry's stored document is fetched and displayed

#### Scenario: Expanding the raw document of a multi-megabyte account
- **WHEN** the operator expands the raw document of an account holding
  thousands of occurrences
- **THEN** the document-level fields are readable within a second, the large
  arrays are shown collapsed with their lengths, and the page remains
  responsive to scrolling and clicking

#### Scenario: Obtaining the whole document
- **WHEN** the operator uses the download link
- **THEN** the complete document is delivered as a file, regardless of its size

#### Scenario: A document request made while the database is unavailable
- **WHEN** the raw document is requested and the database cannot be reached
- **THEN** the response is a machine-readable error, not an HTML page, and the
  expander displays the reason and can be retried
