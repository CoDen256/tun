# Spec Delta

## Purpose

kvern keeps a catalogue of NRK's TV shows and episodes and the state of each one, so the operator can see what is searchable, what is not, and why.

## ADDED Requirements

### Requirement: Every NRK TV programme is known, whether or not it is available

The system SHALL keep an entry for every show, season and episode in NRK's public TV catalogue, including those it cannot get subtitles for. It SHALL NOT download video or audio.

#### Scenario: A blocked show is listed
- **WHEN** NRK marks a show as available in Norway only
- **THEN** the show and its episodes are in the catalogue with the state "Norway only", and no subtitle request is made for them

### Requirement: Each episode has exactly one state

Each episode SHALL have one of these states: *subtitled*, *no subtitles*, *Norway only*, *expired*, *upcoming*, *failed* or *waiting*. A show's state SHALL follow from its episodes: upcoming if all are upcoming; expired if everything that aired has expired; otherwise subtitled if any available episode has subtitles; otherwise Norway only if any is; otherwise no subtitles.

#### Scenario: Mixed show
- **WHEN** a show has seven subtitled episodes and one that is Norway only
- **THEN** the show is "Subtitled" and shows "7 of 8", and that one episode is marked "Norway only"

### Requirement: Geo blocks are respected

The system SHALL NOT use a proxy, VPN, foreign exit or any other means to reach content NRK does not offer at the server's location.

#### Scenario: Norway-only episode is checked again
- **WHEN** the operator presses "Check again" on a Norway-only episode that is still blocked
- **THEN** one ordinary request is made and the answer reads "Still Norway only"

### Requirement: An expired programme keeps its subtitles

When a programme is no longer available at NRK, the system SHALL mark it expired and keep its subtitles.

#### Scenario: A programme expires
- **WHEN** a nightly check finds that a subtitled programme has expired
- **THEN** its transcript can still be read, it is absent from default search results, and it appears when "Include expired shows" is on

### Requirement: Language and translation are derived and can be re-derived

Each subtitled programme SHALL be classified as Bokmål or Nynorsk, and as Norwegian speech, translated or unknown. The classification SHALL be computed from stored originals, so a changed rule is applied without contacting NRK.

#### Scenario: Nynorsk is recognised
- **WHEN** a programme's subtitles use `eg`, `ikkje` and `ein`
- **THEN** it is classified as Nynorsk although NRK labels it only as Norwegian

#### Scenario: Unknown is not hidden
- **WHEN** it cannot be determined whether a programme is translated
- **THEN** its lines appear in default search results

### Requirement: Categories come from NRK

The list of categories SHALL come from NRK's data. A category NRK adds later SHALL appear at the bottom of both category lists, switched on.

#### Scenario: New category
- **WHEN** a check finds a programme in a category not seen before
- **THEN** the category is last in "Order in results" and in "Order of download", switched on in both
