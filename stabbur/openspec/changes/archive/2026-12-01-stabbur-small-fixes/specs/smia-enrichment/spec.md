# Spec Delta

## ADDED Requirements

### Requirement: Audio candidates show the speaker's voice
When an audio candidate from any provider carries a `voice` label, the
suggestion sheet SHALL show it as the candidate's secondary context line. A
candidate carrying both a context and a voice SHALL show both, context first,
joined with " · ". A candidate without a voice SHALL render as before.

#### Scenario: Several dialect recordings of one word
- **WHEN** the Pygmalion provider returns recordings of the same word from Oslo and Bergen
- **THEN** each candidate shows its dialect, so they can be told apart

#### Scenario: Context and voice together
- **WHEN** a candidate has context "ei avis" and voice "Oslo"
- **THEN** its secondary line reads "ei avis · Oslo"

#### Scenario: No voice
- **WHEN** a provider's audio candidate carries no voice
- **THEN** it is shown exactly as before
