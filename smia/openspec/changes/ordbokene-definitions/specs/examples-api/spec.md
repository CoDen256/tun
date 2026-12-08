# Spec Delta — examples-api

One requirement is restated with its placeholder-resolution rule corrected:
abbreviation expansion comes from ordbokene's own published concepts table
rather than a hand-written list. No example text, candidate set or ordering
changes.

## MODIFIED Requirements

### Requirement: Dictionary providers resolve source-specific example encodings
`ordbokene` SHALL walk an article's definitions recursively, since example nodes nest inside definition elements, and SHALL resolve the placeholder markers the API uses inside example quotes by substituting the quote's own usage items in order. An example whose placeholder count does not match its available substitutions SHALL be skipped rather than returned with an unresolved placeholder.

A placeholder item that names one of ordbokene's own abbreviations SHALL be expanded using the expansion published by ordbokene's concepts table, not a locally maintained list — a locally maintained list covering only part of the vocabulary emits raw identifiers for the rest. An identifier absent from the fetched table, or a fetch that fails, SHALL fall back to the identifier itself: a visible gap, never a guess, and never a failed lookup.

`kaikki` SHALL exclude examples that are morphology or derivation illustrations rather than usage examples, since that dump mixes both under the same field.

#### Scenario: Placeholder resolution
- **WHEN** `provider=ordbokene` returns an example whose quote contains a placeholder marker and a corresponding usage item
- **THEN** the candidate's `text` has the placeholder replaced by that item, with no marker character remaining

#### Scenario: Abbreviations are expanded, not emitted raw
- **WHEN** an ordbokene sense resolves an abbreviation such as the one for `til forskjell fra` or `eller lignende`
- **THEN** the sense text carries that expansion, and no candidate's `sense` contains a raw identifier such as `t_forsk_f` or `e_l`

#### Scenario: Unknown abbreviation degrades visibly
- **WHEN** an ordbokene item names an abbreviation absent from the concepts table, or the concepts table could not be fetched
- **THEN** the identifier itself appears and the lookup still returns its candidates

#### Scenario: Example without a placeholder
- **WHEN** an ordbokene example quote contains no placeholder
- **THEN** its text is returned verbatim

#### Scenario: Unresolvable placeholder is skipped
- **WHEN** an ordbokene example's placeholder count does not match its usage items
- **THEN** that example is omitted rather than returned with a literal marker

#### Scenario: Nested examples are found
- **WHEN** an ordbokene article nests examples inside sub-definitions
- **THEN** those examples are found rather than missed by a shallow scan

#### Scenario: kaikki morphology fragments are excluded
- **WHEN** a kaikki entry's examples include a derivation illustration rather than a sentence
- **THEN** it is not returned as a candidate
