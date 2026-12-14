# Spec Delta

## ADDED Requirements

### Requirement: dict.cc <…> marks are annotation groups
For `provider=dictcc_api` and `provider=dictcc_static`, a `<…>` group in a dict.cc term (an abbreviation or symbol mark, `gull <Au>`) SHALL be an annotation group exactly like `{…}` and `[…]`: removed before any headword comparison and from every emitted text. `transcript` SHALL omit it, and its content SHALL appear among the candidate's `senses` brackets like the other labels.

#### Scenario: Two speakers, two recordings
- **WHEN** `dictcc_api` is asked for `et gull`
- **THEN** two candidates with `transcript` `gull`, voices `DasNi23` and `mtbboy1993`, each carry a `sha256`, and the two `sha256` values differ
