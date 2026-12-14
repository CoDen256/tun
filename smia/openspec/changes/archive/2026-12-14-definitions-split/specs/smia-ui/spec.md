# Spec Delta — smia-ui

## ADDED Requirements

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
