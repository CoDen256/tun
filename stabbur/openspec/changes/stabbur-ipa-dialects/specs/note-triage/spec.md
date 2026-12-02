## ADDED Requirements

### Requirement: Transcription prefill walks dialect-major and never takes a partial candidate
Prefill of an empty transcription SHALL wait for part of speech to settle, and SHALL
send it as smia's `pos` hint. It SHALL walk the operator's dialect preference in order.
For each dialect, it SHALL walk the providers in the operator's provider order, with
the existing strict-order rule. It SHALL take the first candidate of that dialect's
group that is not `partial`. A `partial` candidate SHALL never be prefilled.

#### Scenario: Preferred dialect first
- **GIVEN** a dialect preference starting with `central`, and nst first in the provider order
- **WHEN** a verb note `kjøre` is prefilled
- **THEN** the transcription becomes `"çøːr`

#### Scenario: Empty group falls through to the next dialect
- **GIVEN** a dialect preference `west, standard`, and a provider order containing only
  a provider with no dialect data
- **WHEN** a note is prefilled
- **THEN** the transcription is that provider's standard group's first candidate

#### Scenario: Partial is skipped
- **GIVEN** the only candidates for a phrase are `partial`
- **WHEN** the note is prefilled
- **THEN** the transcription stays empty
