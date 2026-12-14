# Spec Delta — smia-ui

## MODIFIED Requirements

### Requirement: The try-it console offers every kind
The kind selector on `/smia/` SHALL list every kind the service registers, including `definitions` and `expressions`, and SHALL NOT list `examples`. Selecting a kind SHALL prefill a ready-to-send example body for that kind, and the provider picker SHALL offer that kind's providers only.

Selecting `definitions` or `expressions` SHALL prefill a body carrying `query`, `lang` and a `provider`, and no `lang_from` or `lang_to`. Results render as the pretty-printed JSON the console already shows for every data kind.

#### Scenario: Expressions is selectable, examples is not
- **WHEN** the operator opens `/smia/` and opens the kind selector
- **THEN** `expressions` and `definitions` appear, and `examples` does not

#### Scenario: Expressions body is prefilled
- **WHEN** the operator selects `expressions`
- **THEN** the request body box holds a valid `/expressions` body, and submitting it unchanged returns a 200

#### Scenario: Providers are per kind
- **WHEN** the operator selects `expressions`
- **THEN** the provider picker offers the `expressions` providers only (at least `ordbokene`)

## ADDED Requirements

### Requirement: The try-it console has a PoS hint dropdown synced with the body
The try-it form SHALL show a "PoS hint" select beside Kind and Provider, offering "— none —" followed by every canonical PoS value in the vocabulary's order. It SHALL stay in two-way sync with the JSON request body:
- Choosing a value writes or overwrites the body's `pos`.
- Choosing "— none —" removes `pos`.
- Editing the body so that it parses updates the select: a canonical `pos` is shown, and an absent one shows "— none —".
- A non-canonical value shows "— none —" with a visible note that the server will reject it.

Selecting a kind SHALL prefill both the body and the select. The select SHALL be disabled with a note for `translations` (which refuses a hint), and hidden for `links` and `stt`. Layout and behaviour follow `mockups/smia-tryit-pos.html` 1-1; its floating MOCKUP tag and fake Send response are mockup chrome only.

#### Scenario: Prefilled hint
- **WHEN** the operator selects kind `definitions`
- **THEN** the body holds `"pos": "verb"` and the PoS select shows `verb`

#### Scenario: Remove the hint
- **WHEN** the operator chooses "— none —" in the PoS select
- **THEN** the body no longer contains a `pos` key, and sending it returns a 200

#### Scenario: Body edits drive the select
- **WHEN** the operator edits the body's `pos` to `adjektiv`, and then to `adj`
- **THEN** the select first shows `adjektiv`, then shows "— none —" with a note that `adj` is not a canonical PoS

#### Scenario: Not offered where refused
- **WHEN** the operator selects kind `translations`, then `links`
- **THEN** the PoS select is disabled with a note for `translations`, and hidden for `links`
