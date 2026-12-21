## MODIFIED Requirements

### Requirement: Prefill is two-phase when the inflection gate is on
With the Inflection gate setting on, Prefill on a word note SHALL run
stage 1 first:
- `/inflections`;
- plus any kind set to Stage 1, which queries the text as written.

Stage 2 (every other kind) SHALL start only on Continue, or after the
context's automatic-continue delay. The delay SHALL run only when Prefill
ran on open in that context, and SHALL stop when the operator Uses another
row, presses Edit, or re-asks the gate.

The gate's re-run SHALL repeat stage 1 — `/inflections` and every Stage-1
kind — against the note's text as it reads at press time, and SHALL NOT start
stage 2. Prefill itself SHALL still be refused while the gate is open; the
re-run is the only way back into stage 1 without continuing.

With the gate off, Prefill SHALL run in one phase.

#### Scenario: Default settings
- **WHEN** a word note is prefilled with default settings
- **THEN** the gate shows with no countdown and stage 2 waits for Continue

#### Scenario: Triage with automatic continue
- **WHEN** Prefill on open is on for Triage and Continue automatically is 5 s
- **THEN** stage 2 starts about 5 s after the gate appears unless the operator Uses a row, presses Edit, or re-asks first

#### Scenario: The re-run stops the countdown
- **GIVEN** the gate is open in Triage with a running automatic-continue countdown
- **WHEN** the operator presses the gate's re-run
- **THEN** the countdown stops, does not restart, and stage 2 has not started

#### Scenario: The re-run repeats stage 1 only
- **GIVEN** the operator has moved the IPA kind to Stage 1
- **WHEN** the operator changes the note's text and presses the gate's re-run
- **THEN** `/inflections` and the IPA lookup are sent again with the new text, and no definitions, audio or expressions lookup is sent

#### Scenario: Prefill is still refused at the gate
- **GIVEN** the gate is open
- **WHEN** the operator presses Prefill
- **THEN** it is refused with the same message as before and no lookup is sent
