## ADDED Requirements

### Requirement: Prefill is two-phase when the inflection gate is on
With the Inflection gate setting on, Prefill on a word note SHALL run
stage 1 first:
- `/inflections`;
- plus any kind set to Stage 1, which queries the text as written.

Stage 2 (every other kind) SHALL start only on Continue, or after the
context's automatic-continue delay. The delay SHALL run only when Prefill
ran on open in that context, and SHALL stop when the operator Uses another
row or presses Edit.

With the gate off, Prefill SHALL run in one phase.

#### Scenario: Default settings
- **WHEN** a word note is prefilled with default settings
- **THEN** the gate shows with no countdown and stage 2 waits for Continue

#### Scenario: Triage with automatic continue
- **WHEN** Prefill on open is on for Triage and Continue automatically is 5 s
- **THEN** stage 2 starts about 5 s after the gate appears unless the operator Uses a row or presses Edit first

### Requirement: Senses are prefilled from the base provider's leading group
Senses Prefill SHALL take, from the first enabled Definitions provider that
answers:
- the senses of smia's leading `(pos, gender)` candidate;
- at most N senses, and at most M examples each;
- only the languages ticked for that provider.

It SHALL NOT merge across providers. It SHALL leave a note that already has
senses alone, unless Force is used.

#### Scenario: Caps and languages
- **WHEN** N=2, M=1, dict.cc is the base provider with only `en` ticked
- **THEN** the note gets exactly 2 senses, each with only an `en` line and at most 1 example

## REMOVED Requirements

### Requirement: A prefilled field shows which provider supplied its value
**Reason**: Operator direction (2026-12-10, SM16). Provider badges beside
field labels are removed everywhere.
**Migration**: None. Where the model stores provenance (a sense's
`provider`), it is kept, just not drawn.
