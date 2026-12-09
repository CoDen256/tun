# Spec Delta — smia-ui

## MODIFIED Requirements

### Requirement: The try-it console offers every kind
The kind selector on `/smia/` SHALL list every kind the service registers, including `definitions` and `expressions`, and SHALL NOT list `examples`. Selecting a kind SHALL prefill a ready-to-send example body for that kind, and the provider picker SHALL offer that kind's providers only.

Selecting `definitions` SHALL prefill a body carrying `query`, `lang_from`, `lang_to` and a `provider`. Selecting `expressions` SHALL prefill a body carrying `query` and a `provider`. Results render as the pretty-printed JSON the console already shows for every data kind.

#### Scenario: Expressions is selectable, examples is not
- **WHEN** the operator opens `/smia/` and opens the kind selector
- **THEN** `expressions` and `definitions` appear, and `examples` does not

#### Scenario: Expressions body is prefilled
- **WHEN** the operator selects `expressions`
- **THEN** the request body box holds a valid `/expressions` body, and submitting it unchanged returns a 200

#### Scenario: Providers are per kind
- **WHEN** the operator selects `expressions`
- **THEN** the provider picker offers the `expressions` providers only (at least `ordbokene`)
