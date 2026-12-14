## ADDED Requirements

### Requirement: The inflections lookup sends the note text and its part of speech
An inflections lookup, from the suggestion panel or Prefill, SHALL send `{query, lang, pos?}` where `query` is the note's text as written and `pos` is the note's part of speech when set. Slot values SHALL be stored as smia returns them. `dictcc_api` SHALL NOT be offered as an inflections provider.

#### Scenario: Request body
- **WHEN** inflections are looked up for a note with text `et ting` and no part of speech
- **THEN** the request body carries `query: "et ting"` and no `pos`

#### Scenario: dict.cc not offered
- **WHEN** the operator opens the inflections provider list in settings
- **THEN** it lists `ordbank` and `kaikki` only
