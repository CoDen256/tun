# Spec Delta

## ADDED Requirements

### Requirement: Recording places sort biggest first inside a dialect
Inside a dialect group of the Audio and IPA sheets, rows SHALL be ordered by
the fixed place rank Oslo, Fredrikstad, Elverum · Trondheim, Malm · Tromsø,
Sandnessjøen, with unranked or empty places after them in smia's order.
Audio and IPA Prefill SHALL take places in the same rank within a dialect.

#### Scenario: East on ord
- **WHEN** the Audio sheet for a word with Oslo and Elverum recordings is open
- **THEN** inside the east group every Oslo row is above every Elverum row
