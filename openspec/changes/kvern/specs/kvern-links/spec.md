# Spec Delta

## Purpose

Another service in tun, first of all smia, can ask kvern where a word or phrase is said on NRK and get addresses a person can open.

## ADDED Requirements

### Requirement: A query is answered with NRK links

`GET /api/links?q=<query>&limit=<n>` SHALL answer with the query, the number of matching lines, the address of the full search in kvern, and up to `limit` best lines (default 5, at most 50). Each line SHALL carry its text, show, episode, date, start time, language and its NRK address with the time, minus the operator's lead.

#### Scenario: A phrase with hits
- **WHEN** `/api/links?q=gå på trynet` is called
- **THEN** each returned line carries an address that opens NRK at that line

### Requirement: The search address is public

The address of the full search SHALL be the site's public, absolute address of kvern's search page for the query, for every caller, internal ones included. Without a configured public address it SHALL be built from the gateway's forwarded prefix. *(Added by `smia/openspec/changes/kvern-link-provider` task 1.3.)*

#### Scenario: An internal caller
- **WHEN** `/api/links` is called with the internal credential and no gateway header
- **THEN** `search_url` starts with the public address and opens the search for the query

### Requirement: Links follow the search page

The query language, default filters, ranking, category switches and ignores SHALL be those of the search page. Lines SHALL come from different shows as long as there are enough.

#### Scenario: Same first line
- **WHEN** the same query is run on the search page and through the endpoint
- **THEN** the first link is the line the search page shows first

#### Scenario: Ignored show
- **WHEN** the best line belongs to an ignored show
- **THEN** it is neither returned nor counted

#### Scenario: No hits
- **WHEN** nothing matches
- **THEN** the answer is successful, with a total of 0 and no links

### Requirement: Only internal callers and the operator are answered

The endpoint SHALL accept the internal service credential or a request verified by the gateway, and refuse everything else.

#### Scenario: No credential
- **WHEN** the endpoint is called without a credential
- **THEN** it is refused

### Requirement: Unavailability is quick and clear

When search is unavailable, the endpoint SHALL say so within 1 second with an error status, never with an empty success.

#### Scenario: Database down
- **WHEN** the database is down
- **THEN** the caller gets an error status and can leave the link out
