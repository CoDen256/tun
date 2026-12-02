# Spec Delta — candidate-contract

## Purpose

The conventions every smia lookup kind shares about its candidates: part of speech carried as structured data, an optional part-of-speech hint that only orders, and smia ordering them so the first candidate is the one to take — so callers never parse, map or guess.

## ADDED Requirements

### Requirement: Part of speech is a structured canonical field
A candidate that a provider can attribute to a part of speech SHALL carry `pos` with one of the canonical values `substantiv`, `verb`, `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk` (amended 2026-12-02, inflections walk IF8: one vocabulary identical in smia and stabbur), or, in a kind that merges identical answers serving several parts of speech (`/ipa`), a list of these values. A candidate whose part of speech is unknown SHALL omit `pos`. No candidate SHALL encode part of speech only inside another string field.

#### Scenario: English source tag mapped
- **WHEN** a provider's source marks an entry `noun`
- **THEN** the candidate carries `pos: "substantiv"`

#### Scenario: Source PoS outside the core six
- **WHEN** a provider's source marks an entry `name` or `pron`
- **THEN** the candidate carries `pos: "egennavn"` or `pos: "pronomen"` respectively

### Requirement: An optional pos hint orders candidates and never filters them
Kinds that adopt this contract SHALL accept an optional `pos` request field holding one of the canonical values. When present, candidates attributed to that part of speech SHALL be ordered ahead of others according to the kind's ranking rules. The set of candidates returned SHALL be identical with and without the hint; only their order may differ. The hint SHALL be part of the request's cache identity.

#### Scenario: Same candidates either way
- **WHEN** the same request is sent with `pos: "adjektiv"` and without `pos`
- **THEN** both responses contain the same candidates, possibly in a different order

#### Scenario: Unknown hint value
- **WHEN** a request carries `pos` outside the canonical values
- **THEN** the request is rejected with a client error

### Requirement: Order is the only priority; no candidate is flagged best
Candidates SHALL be returned in smia's priority order, and a caller that takes one value SHALL take the first suitable candidate. No candidate SHALL carry a `best` field.

#### Scenario: No best flag
- **WHEN** any kind returns candidates
- **THEN** none carries a `best` field

#### Scenario: A list of parts of speech
- **WHEN** `/ipa` merges one transcription that serves a verb and a noun
- **THEN** that candidate carries `pos: ["verb", "substantiv"]`
