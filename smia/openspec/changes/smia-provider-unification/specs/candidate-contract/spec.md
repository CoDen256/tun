# Spec Delta — candidate-contract

## Purpose

The conventions every smia lookup kind shares about its candidates: part of speech carried as structured data, an optional part-of-speech hint that only orders, and smia naming its own best pick — so callers never parse, map or guess.

## ADDED Requirements

### Requirement: Part of speech is a structured canonical field
A candidate that a provider can attribute to a part of speech SHALL carry `pos` with one of `substantiv`, `adjektiv`, `verb`, `adverb`, `preposisjon`, `konjunksjon`. A candidate whose part of speech is unknown, or falls outside these six values, SHALL omit `pos`. No candidate SHALL encode part of speech only inside another string field.

#### Scenario: English source tag mapped
- **WHEN** a provider's source marks an entry `noun`
- **THEN** the candidate carries `pos: "substantiv"`

#### Scenario: Non-canonical source PoS
- **WHEN** a provider's source marks an entry `name` or `pron`
- **THEN** the candidate has no `pos` field

### Requirement: An optional pos hint orders candidates and never filters them
Kinds that adopt this contract SHALL accept an optional `pos` request field holding one of the six canonical values. When present, candidates attributed to that part of speech SHALL be ordered ahead of others according to the kind's ranking rules. The set of candidates returned SHALL be identical with and without the hint; only their order may differ. The hint SHALL be part of the request's cache identity.

#### Scenario: Same candidates either way
- **WHEN** the same request is sent with `pos: "adjektiv"` and without `pos`
- **THEN** both responses contain the same candidates, possibly in a different order

#### Scenario: Unknown hint value
- **WHEN** a request carries `pos` outside the six canonical values
- **THEN** the request is rejected with a client error

### Requirement: smia flags its best pick
Each response of a kind that adopts the best pick SHALL mark at most one candidate with `best: true` — the candidate smia would choose for the caller under the kind's rules. A response with at least one candidate SHALL mark exactly one unless the kind's rules say no candidate is suitable. No other candidate SHALL carry a `best` field set to true. `/examples` does NOT adopt the best pick: its candidates never carry `best`, because the caller picks per example type.

#### Scenario: Best pick present
- **WHEN** a lookup of a kind that adopts the best pick returns one or more candidates
- **THEN** exactly one of them carries `best: true`

#### Scenario: Examples carry no best pick
- **WHEN** `POST /examples` returns candidates from any provider
- **THEN** no candidate carries a `best` field
