# smia-ui Specification

## Purpose
TBD - created by archiving change smia-ui-tts-polish. Update Purpose after archive.
## Requirements
### Requirement: Section order
The smia operator page SHALL show its sections in the order Provider catalog, Manual try-it, Provider health.

#### Scenario: Health below try-it
- **WHEN** the operator opens `/smia/`
- **THEN** the Provider health section appears below the Manual try-it section

### Requirement: Inline playback in the try-it result
For a `tts` response, the try-it result SHALL render the pretty-printed JSON with a play control beside every line carrying a `sha256` value, and SHALL NOT render a separate list of audio players. The control SHALL fetch `GET /tts/{sha256}`, show a loading state, then play on activation, show a stop state while playing, and show an error state carrying the HTTP status when the fetch fails. At most one candidate SHALL play at a time. The control SHALL contribute no characters to a text selection of the result.

#### Scenario: Play a candidate inline
- **WHEN** a `tts` try-it returns three candidates and the operator clicks the control beside the second `sha256`
- **THEN** that candidate's audio plays and its control shows the stop state

#### Scenario: Copy stays clean JSON
- **WHEN** the operator selects the whole result and copies it
- **THEN** the clipboard text parses as JSON after the `HTTP 200` line, with no play glyphs

### Requirement: The try-it console offers every kind
The kind selector on `/smia/` SHALL list every kind the service registers, including `definitions`, and selecting one SHALL prefill a ready-to-send example body for that kind. Selecting `definitions` SHALL prefill a body carrying `query`, `lang_from`, `lang_to` and a `provider`, and the provider picker SHALL offer that kind's providers only.

No page beyond the console is added for `definitions`: its result renders as the pretty-printed JSON the console already shows for every data kind (operator, 2026-12-08).

#### Scenario: Definitions is selectable
- **WHEN** the operator opens `/smia/` and opens the kind selector
- **THEN** `definitions` appears in the list alongside `translations`

#### Scenario: Example body is prefilled
- **WHEN** the operator selects `definitions`
- **THEN** the request body box holds a valid `/definitions` body with `query`, `lang_from` and `lang_to`, and submitting it unchanged returns a 200

#### Scenario: Providers are per kind
- **WHEN** the operator selects `definitions`
- **THEN** the provider picker offers `dictcc_api`, `dictcc_static`, `lexin` and `google`, and does not offer `bing` or `deepl`

#### Scenario: Translations no longer offers the dictionary providers
- **WHEN** the operator selects `translations`
- **THEN** the provider picker offers `bing`, `deepl` and `google` only
