# Spec Delta

## Purpose

kvern reads NRK's catalogue and subtitles once in full and then every night, politely, in the operator's order, and in a way that survives any interruption.

## ADDED Requirements

### Requirement: The first full crawl is started by the operator and survives restarts

Nothing SHALL be crawled until the operator starts it. Progress SHALL be stored per programme, so that a stop, restart, deploy or crash neither loses nor repeats finished work.

#### Scenario: Restart in the middle
- **WHEN** the crawler is killed during a crawl and starts again
- **THEN** it continues with the next unfinished programme, and the number of finished programmes is not lower than before

#### Scenario: UI restart
- **WHEN** only the web service is restarted
- **THEN** the crawl continues without interruption

### Requirement: The operator can pause, resume and change speed at any time

Pause, resume, speed, category order and category switches SHALL take effect from the next programme, without restarting the crawl. Speeds are 0.5, 1, 1.5, 2, 3 and 4 requests per second; the default is 1.

#### Scenario: Pause
- **WHEN** the operator presses Pause
- **THEN** at most the programme in progress is finished, and no further request is made until Resume

### Requirement: Crawl order is the operator's own list

The crawl SHALL work through categories in the "Order of download" list. A category switched off there SHALL NOT be downloaded; what was already downloaded stays searchable. This list SHALL be independent of the results list. A title's category SHALL come only from its own page; until that is read it is under "Other", and series there are opened before anything is downloaded.

#### Scenario: Reorder during the crawl
- **WHEN** the operator moves News to the top while Culture is being downloaded
- **THEN** the next programme fetched is from News

#### Scenario: Switched off for the crawl only
- **WHEN** Sport is off for download and on for results, with some sport already downloaded
- **THEN** no further sport is downloaded and the existing sport lines are still found

### Requirement: One speed limit covers every request to NRK

All requests, including nightly checks and "Check again", SHALL together stay within the chosen speed. When NRK answers "too many requests", the system SHALL stop all requests for the time NRK asks (10 minutes if it does not say), record it in the history, and then continue.

#### Scenario: NRK asks to slow down
- **WHEN** NRK answers 429 with `Retry-After: 600`
- **THEN** no request is made for 600 seconds, the crawler page says when it continues, and the history gains the row "NRK asked to slow down"

### Requirement: Progress and finish time are shown honestly

The system SHALL report finished programmes, the total, counts per state and category, the programme in progress, and the time left at the current speed. While the total is not yet fully known, the total and the time left SHALL be labelled "about".

#### Scenario: Changing the speed
- **WHEN** the operator doubles the speed
- **THEN** the time left is roughly halved at once

### Requirement: Nightly checks find what changed

When switched on, a check SHALL run every night at the set time (default 03:00). It SHALL find new programmes, download their subtitles, and update states. The operator can also start a check at any time. A check SHALL run even while a full crawl is unfinished, which then continues.

#### Scenario: New episode
- **WHEN** NRK publishes a new subtitled episode and the nightly check runs
- **THEN** its lines are searchable afterwards and the check's history row counts them

#### Scenario: Corrected subtitles
- **WHEN** "Fetch new subtitles again after a week" is on and a programme's subtitles changed within a week of publication
- **THEN** the newer version replaces the older one in search

#### Scenario: Norway-only shows are rechecked
- **WHEN** "Recheck Norway-only shows every month" is on
- **THEN** every Norway-only show is checked at least once in any 31 days

### Requirement: Ignored shows are not fetched

The system SHALL NOT fetch new subtitles for an ignored show or episode, and SHALL keep what it already has. When ignoring ends, it SHALL fetch what was missed.

#### Scenario: Stop ignoring
- **WHEN** a show that gained three subtitled episodes while ignored is restored
- **THEN** those three episodes are downloaded by the next check at the latest

### Requirement: Failures are visible and can be retried

A failed programme SHALL be retried once, then recorded with its reason. It SHALL be tried again in the next nightly check, or when the operator presses "Try failed again".

#### Scenario: Retry succeeds
- **WHEN** the operator retries a run with 2 failures and both succeed
- **THEN** the row no longer shows "2 failed" and the lines are counted

#### Scenario: Unexpected answer
- **WHEN** NRK's answer does not have the expected shape
- **THEN** nothing is stored from it, and the failure is recorded with that reason

### Requirement: Every run is kept in a history

Full crawls, trials, nightly and manual checks, and pauses requested by NRK SHALL each leave a row with time, kind, lines added, duration or failures, and details on request.

#### Scenario: Opening a run
- **WHEN** the operator opens a nightly check in the history
- **THEN** it lists programmes with the lines added or the reason nothing was, and a count of the rest

### Requirement: A small trial can run before the full crawl

The system SHALL be able to crawl a given number of programmes spread over all categories and report how many were subtitled, had no subtitles, or were Norway only.

#### Scenario: Trial of 200
- **WHEN** a trial of 200 programmes runs
- **THEN** the history shows "Trial, 200 programmes" with the three counts, and the full crawl later skips those programmes

#### Scenario: Watching and stopping a trial
- **WHEN** a trial is running
- **THEN** the crawler page shows how many of its programmes are done and offers "Stop trial", which keeps what was fetched and does not start the full crawl

#### Scenario: A sample, not the catalogue
- **WHEN** a trial runs against a catalogue of thousands of shows
- **THEN** it reads only a few shows per category before fetching programmes

#### Scenario: Title list cannot be read
- **WHEN** a title list has an unexpected shape
- **THEN** the trial or crawl stops, and its history row gives the reason
