## REMOVED Requirements

### Requirement: An assembled phrase transcription is offered only when the provider supplies one, and is never fabricated
**Reason**: smia now always assembles a phrase per dialect group and flags incomplete
ones as `partial`. There is no client-side assembly left to restrict.
**Migration**: The transcription panel shows smia's phrase candidates
(`smia-enrichment` change).

## ADDED Requirements

### Requirement: The transcription panel is provider-major and never collapses dialects
The transcription panel SHALL show one box per enabled provider — the same box the
other suggestion kinds use — with dialect sections **inside** each box, in the
operator's dialect order, restricted to dialects that are on. Every dialect with data
from that provider SHALL get its own section and its own row, **even when the
transcription string is identical across dialects**; rows SHALL NOT be merged, and no
row SHALL be labelled with a list of the dialects it covers. Dialects a provider has
no data for SHALL be named together on one muted line rather than shown as empty
sections.

A candidate's `pos` list and its `place` SHALL be visible. A candidate's
`notation` SHALL NOT be displayed — it orders candidates inside a dialect and is
not shown to the operator. A `pos` list that does not
contain the note's part of speech SHALL still be shown, muted rather than
highlighted — part of speech orders candidates and never filters them. A `partial`
candidate SHALL carry a visible partial marker. smia's `tokens` breakdown SHALL be
read-only, with no per-token action.

#### Scenario: One transcription in all six dialects
- **GIVEN** a word whose transcription is `'seː` in all six dialects
- **WHEN** its transcription panel is opened with nst enabled
- **THEN** nst's box holds six dialect sections, each with its own `'seː` row

#### Scenario: A provider's gaps are one line
- **WHEN** a provider has data for three of the dialects that are on
- **THEN** its box shows three sections and names the other dialects together on one muted line

#### Scenario: Notation is not shown
- **WHEN** a dialect section holds a phonetic and a phonemic transcription
- **THEN** both rows are shown in smia's order and neither is labelled `phonetic` or `phonemic`

#### Scenario: Using a candidate replaces the field
- **WHEN** the operator uses any candidate row
- **THEN** the transcription field's whole value is replaced by that candidate's, and the row shows as used
