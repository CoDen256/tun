## MODIFIED Requirements

### Requirement: The audio lookup sends the part-of-speech hint and the article
`POST /api/enrich/tts` SHALL carry `query` and `lang`, plus `pos` (the
note's part of speech, when set). For a `substantiv` note with an article
in its inflections, that article SHALL be prefixed to `query` — it is the
gender hint. No `gender` field SHALL be sent. stabbur SHALL NOT strip the
infinitive marker, an article or parentheses from the query — smia reduces
it to its base form.

#### Scenario: A noun note's gender reaches smia
- **GIVEN** a `substantiv` note `fyr` whose inflections article is `et`
- **WHEN** its audio lookup runs
- **THEN** the request carries `query: "et fyr"` and `pos: "substantiv"`, and no `gender` field

#### Scenario: No hint when the note has no part of speech
- **WHEN** the note's part of speech is empty
- **THEN** the request omits `pos`, and `query` carries no article unless the note is a noun with one

### Requirement: Audio prefill takes smia's first candidate
The audio Prefill step SHALL walk the operator's provider order and take
`candidates[0]` of the first provider answering with a candidate that
carries a `sha256`, without re-ordering candidates by part of speech.
Manual-link providers SHALL be walked past.

#### Scenario: The first candidate is attached
- **WHEN** audio prefill runs and the first answering provider returns candidates
- **THEN** the first candidate's audio is stored on the note, and no other candidate is considered

#### Scenario: A shared recording fills an adjective note
- **GIVEN** a note `rett` with part of speech `adjektiv`
- **WHEN** audio prefill runs against dict.cc
- **THEN** the one recording of `rett` is attached, rather than nothing
