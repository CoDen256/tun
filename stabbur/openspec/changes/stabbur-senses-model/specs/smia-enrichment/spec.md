## ADDED Requirements

### Requirement: Transcription candidates are grouped by dialect and Use replaces
The IPA suggestion sheet SHALL group candidates by `dialect`:
- in the operator's IPA dialect order;
- requesting and drawing only enabled dialects;
- with providers in their configured order within a dialect.

Each row SHALL show:
- the transcription with no `/…/`;
- a PoS badge from the candidate's `pos` list, highlighted when it matches
  the note's PoS and absent when there is none.

Use SHALL replace the transcription field.

#### Scenario: Turning a dialect off
- **WHEN** `north` is switched off in Settings → IPA
- **THEN** the IPA sheet shows no north group and no request for north candidates is made

#### Scenario: Use replaces
- **WHEN** the field holds `²tɑŋkən` and the operator Uses `¹tɑŋkən`
- **THEN** the field reads exactly `¹tɑŋkən`

### Requirement: The audio sheet renders links, then unassigned speakers, then dialects
The audio sheet SHALL render in this order:
1. a Links box with the enabled link providers from `/links`, each opening
   a new tab;
2. the Unassigned group (dict.cc speakers without a dialect);
3. the dialect groups in the audio dialect order.

Each row SHALL show the `transcript` once, a PoS badge as for transcription
candidates, and `senses` and place/voice muted. A superset recording SHALL be
visibly distinguishable.

#### Scenario: Links on top
- **WHEN** the audio sheet opens for `rett` with forvo and filmot enabled
- **THEN** the first box is Links with forvo and filmot, followed by Unassigned, followed by the dialect groups

### Requirement: Audio bytes are fetched on demand, except the Prefill pick
On opening the audio sheet, stabbur SHALL fetch the bytes of the Prefill pick
only. Any other row's bytes SHALL be fetched when its ▶ is pressed. A
superset row SHALL first request `/tts` for its own `transcript`.

#### Scenario: Clicking another row
- **WHEN** the sheet is open and the operator presses ▶ on a row that is not the Prefill pick
- **THEN** exactly one new audio fetch for that row is made, and none for the other rows

### Requirement: Audio and IPA Prefill pick by configured priority
Prefill SHALL pick, walking the configured dialect list (for audio,
Unassigned at its configured place) and then providers in order:
- audio: the first exact (non-superset) recording;
- IPA: the first non-partial candidate.

The render order SHALL NOT affect the pick.

#### Scenario: Unassigned rendered first, picked last
- **WHEN** default settings are used and dict.cc has an unassigned exact `rett` recording and pygmalion has east recordings
- **THEN** the Unassigned row is drawn above the east group, but Prefill attaches the first east pygmalion recording

## REMOVED Requirements

### Requirement: Using a transcription candidate adds to the field
**Reason**: smia assembles phrase transcriptions itself, so appending tokens
is obsolete. Use now replaces (SM26).
**Migration**: None.

### Requirement: A transcription's variety is available on hover only
**Reason**: Candidates are grouped by `dialect` visibly; `variety` no longer
exists in smia's response (SM26).
**Migration**: None.
