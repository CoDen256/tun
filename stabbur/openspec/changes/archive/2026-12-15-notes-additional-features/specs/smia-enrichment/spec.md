## ADDED Requirements

### Requirement: A superset recording resolves to its own speaker
When the operator plays or uses a superset `/tts` candidate, stabbur SHALL
resolve it to the recording with the same transcript and the same speaker:
the same `voice` when the candidate has one, and otherwise the same
`dialect` and `place`. It SHALL NOT fall back to another speaker's recording.
Candidates of different speakers SHALL be loaded and cached separately.

#### Scenario: Two dict.cc speakers of one phrase
- **GIVEN** the Audio sheet for `gull` lists two dict.cc superset rows `et gull` with different voices
- **WHEN** the operator plays each
- **THEN** each plays a different recording

#### Scenario: The speaker's recording is missing
- **WHEN** the transcript's `/tts` answer holds no recording by the row's speaker
- **THEN** the row shows "Could not load that recording" and plays nothing
