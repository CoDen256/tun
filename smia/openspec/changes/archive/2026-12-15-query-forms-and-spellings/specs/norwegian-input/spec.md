## ADDED Requirements

### Requirement: Slash-joined articles are articles
The facility SHALL treat a first token made of two or more of `en`, `ei`,
`et` joined by `/`, in any order and compared case-insensitively, exactly as
it treats a bare `en`/`ei`/`et`. Such a token SHALL be stripped into the
prefix-stripped variant and SHALL be reported as the query's article. It
SHALL never be read as a verb or a particle. The two-token minimum applies
unchanged.

#### Scenario: en/ei gains a bare-noun variant
- **WHEN** the facility is given `"en/ei utfordring"`
- **THEN** its variants include `"utfordring"` and its parsed article is `en/ei` with base `utfordring`

#### Scenario: Reversed order is an article too
- **WHEN** the facility is given `"ei/en utfordring"` or `"en/et skrik"`
- **THEN** the parsed article is `ei/en` / `en/et`, the base is `utfordring` / `skrik`, and no particle or verb part of speech is reported

#### Scenario: A lone slash article is not stripped
- **WHEN** the facility is given `"en/ei"`
- **THEN** it returns exactly `["en/ei"]`

### Requirement: The article never reaches a provider's lookup
Every provider of `/definitions`, `/expressions`, `/tts`, `/ipa` and
`/inflections` SHALL find the entries for a query's base form when the query
starts with any article, bare or slash-joined. The article SHALL influence
only candidate order.

#### Scenario: dict.cc answers a slash-article noun
- **WHEN** `/definitions` is called with `{query: "en/ei utfordring", provider: "dictcc_api"}`
- **THEN** the answer holds the same candidates as for `{query: "utfordring"}`
