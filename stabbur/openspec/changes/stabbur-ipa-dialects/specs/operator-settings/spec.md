## ADDED Requirements

### Requirement: The operator orders the six pronunciation dialects
Settings SHALL offer an ordered list of the six dialects: standard, east, southwest,
west, central, north. The operator can reorder it. When unset, it SHALL read as that
order. Transcription prefill SHALL follow it.

#### Scenario: Default order
- **GIVEN** no stored dialect preference
- **WHEN** the settings page is opened
- **THEN** the dialect list reads standard, east, southwest, west, central, north

#### Scenario: Reordered and persisted
- **WHEN** the operator moves `central` to the top and reloads the page
- **THEN** the list starts with `central`
