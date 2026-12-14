## ADDED Requirements

### Requirement: Inflection and part-of-speech prefill follow smia's order and detection
Prefill SHALL fill an empty part of speech from `detected.pos` of the inflections lookup, and SHALL fill the inflection fields from the first candidate of the first answering provider in the operator's strict order. stabbur SHALL NOT reorder, filter or re-map `/inflections` candidates. When the part of speech changes, the inflections lookup SHALL re-run with the new value as the hint.

#### Scenario: PoS from the text
- **WHEN** a note with text `ta på` and no part of speech is prefilled
- **THEN** its part of speech becomes `verb` and presens reads `tar på`

#### Scenario: Hint decides the paradigm
- **WHEN** a note `kastet` with part of speech `substantiv` is prefilled
- **THEN** the noun fields are filled from `et kast`, not from the verb `kaste`
