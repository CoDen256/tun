## ADDED Requirements

### Requirement: Two-stage prefill is configurable
Settings → Enrichment SHALL offer: a **Two-stage prefill** toggle
(default off); a **delay before stage 2** in seconds (default 5), shown
only while the toggle is on; and a per-kind **Stage 1 / Stage 2** choice
for `ipa`, `translations`, `examples` and `audio` (default Stage 2).
`inflections` SHALL be shown as fixed to Stage 1 and SHALL NOT be
choosable.

#### Scenario: Defaults
- **WHEN** the settings page is opened on an installation that has never set these
- **THEN** two-stage prefill is off, the delay field is hidden, and every choosable kind reads Stage 2

#### Scenario: The delay appears with the toggle
- **WHEN** the operator turns two-stage prefill on
- **THEN** the delay field appears showing 5 seconds, and the per-kind choices become editable

#### Scenario: A kind promoted to stage 1
- **WHEN** `ipa` is set to Stage 1 and Prefill runs
- **THEN** the IPA lookup runs before the pause, and the strip appears once both it and the identification have landed

#### Scenario: inflections cannot be moved
- **WHEN** the per-kind choices are rendered
- **THEN** `inflections` shows Stage 1 in a disabled control
