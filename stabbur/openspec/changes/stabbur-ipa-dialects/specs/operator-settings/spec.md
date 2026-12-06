## ADDED Requirements

### Requirement: The operator orders the six pronunciation dialects and switches them on or off
Settings SHALL offer an ordered list of the six dialects: standard, east, southwest,
west, central, north. The operator can reorder it and can switch each dialect on or
off. When unset, it SHALL read as that order with every dialect on. Transcription
prefill SHALL follow the order and SHALL skip a dialect that is off.

A dialect that is off SHALL NOT be rendered in the transcription panel at all, and
SHALL NOT be named on a provider's "no data" line — "off" is the operator's choice
and "no data" is the provider's, and the two SHALL be visually distinct. With every
dialect off, each provider box SHALL say so and prefill SHALL fill nothing, which is
not an error.

#### Scenario: Default order
- **GIVEN** no stored dialect preference
- **WHEN** the settings page is opened
- **THEN** the dialect list reads standard, east, southwest, west, central, north

#### Scenario: Reordered and persisted
- **WHEN** the operator moves `central` to the top and reloads the page
- **THEN** the list starts with `central`

#### Scenario: A dialect switched off disappears from the panel
- **WHEN** the operator switches `standard` off and opens a transcription panel for a word nst has standard data for
- **THEN** no provider box shows a `standard` section, and `standard` is not named on any provider's "no data" line

#### Scenario: Off is persisted and skipped by prefill
- **WHEN** `standard` is off, nst is the first provider, and an empty verb note `tømmer` is prefilled
- **THEN** the transcription is filled from the first dialect that is on, and not from `standard`

#### Scenario: Every dialect off
- **WHEN** all six dialects are switched off
- **THEN** each provider box states that every dialect is off, and prefill leaves the transcription empty without reporting an error
