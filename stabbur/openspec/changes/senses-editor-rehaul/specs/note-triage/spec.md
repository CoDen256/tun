# Spec Delta

## MODIFIED Requirements

### Requirement: Senses are prefilled from the base provider's leading group
Senses Prefill SHALL take, from the first enabled Definitions provider that
answers:
- the senses of smia's leading `(pos, gender)` candidate;
- at most N senses, and at most M examples each;
- only the languages ticked for that provider.

It SHALL NOT merge across providers' answers. On a note that already has
senses it SHALL add to them (`senses-editor-rehaul` SR8): an incoming sense
sharing at least one equal pill with an existing sense SHALL merge into it
by the pill-union merge; every other incoming sense SHALL be appended.

#### Scenario: Caps and languages
- **WHEN** N=2, M=1, dict.cc is the base provider with only `en` ticked
- **THEN** the note gets exactly 2 senses, each with only an `en` line and at most 1 example

#### Scenario: A note that already has a sense
- **WHEN** a note `fyr` with one sense `nb:["mann"]` is prefilled from ordbokene answering `mann, kar` / `ild` / `fyrrom` / `fyringsanlegg`
- **THEN** the note has four senses: ① `nb:["mann","kar"]`, then `ild`, `fyrrom`, `fyringsanlegg`

#### Scenario: Prefill twice
- **WHEN** Prefill runs a second time on the same note with the same answer
- **THEN** the senses are unchanged
