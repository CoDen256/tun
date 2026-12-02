## MODIFIED Requirements

### Requirement: Creating a word note prefills inflection fields by part of speech
The system SHALL present the correct set of inflection fields for the
selected part of speech immediately upon selection, rather than a blank or
generic field for the operator to shape by hand. The verb fields SHALL be
infinitiv, presens, preteritum, perfektum, perfektum partisipp (m/f),
perfektum partisipp nøytrum, perfektum partisipp flertall and presens
partisipp.

#### Scenario: Selecting "verb" while creating a word note
- **WHEN** the operator selects `pos=verb` on the new-note form
- **THEN** the infinitiv/presens/preteritum/perfektum fields and the four participle fields appear, empty
  and ready to fill, with no other PoS's fields shown

## ADDED Requirements

### Requirement: The part-of-speech picker offers smia's full vocabulary
The part-of-speech picker SHALL offer exactly the thirteen values `substantiv`, `verb`, `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk`, the same vocabulary smia uses. A value without an inflection shape SHALL show no paradigm fields.

#### Scenario: A part of speech without a paradigm
- **WHEN** the operator selects `pronomen`
- **THEN** no inflection fields are shown and the "No paradigm for pronomen" notice appears
