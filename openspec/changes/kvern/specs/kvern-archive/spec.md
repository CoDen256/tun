# Spec Delta

## Purpose

Everything downloaded from NRK is kept in its original form, everything else can be rebuilt from it, and all of it can be backed up and restored without asking NRK again.

## ADDED Requirements

### Requirement: Originals are kept unchanged

The system SHALL keep every subtitle file exactly as NRK served it, together with the list of tracks it was chosen from. When a file is replaced by a newer version, the newer version is kept.

#### Scenario: Comparing with NRK
- **WHEN** a stored file is unpacked
- **THEN** it is byte for byte what NRK served

### Requirement: The search index can be rebuilt offline

The search index SHALL be rebuildable from the stored files and the database with one documented command and no request to NRK. The previous index SHALL keep answering until the new one is ready.

#### Scenario: Index deleted
- **WHEN** the index is deleted and rebuilt
- **THEN** the same query gives the same results as before, and no request was made to NRK

### Requirement: Yearly archives

The system SHALL keep one compressed archive per programme year containing that year's original files and catalogue entries. After a finished check, and when the operator presses "Back up now", only years whose content changed SHALL be rewritten. A failed write SHALL leave the previous archive intact. The folder SHALL be configurable.

#### Scenario: Nothing changed in 2014
- **WHEN** a nightly check adds only programmes from 2026
- **THEN** the 2026 archive is rewritten and the 2014 archive is untouched

#### Scenario: Restore
- **WHEN** an empty kvern is restored from the archives
- **THEN** all archived programmes are searchable without a request to NRK

### Requirement: The archives can be downloaded

The system SHALL offer every yearly archive as one file to download from Settings. An interrupted download SHALL be recognisable as failed.

#### Scenario: A copy off the server
- **WHEN** the operator downloads the archives and an empty kvern is restored from that file
- **THEN** all archived programmes are searchable without a request to NRK

#### Scenario: Nothing archived yet
- **WHEN** no archive has been written
- **THEN** Settings offers no download

### Requirement: The operator's own data is in the daily backup

Settings, both category lists, saved and recent searches, ignores and the crawl history SHALL be part of the daily database backup. Rebuildable data (catalogue, programmes, word forms) SHALL be left out of it, with its source recorded.

#### Scenario: Restoring the dump
- **WHEN** the daily dump is restored into an empty database and the archives are imported
- **THEN** ignored shows are still ignored and saved searches are present
