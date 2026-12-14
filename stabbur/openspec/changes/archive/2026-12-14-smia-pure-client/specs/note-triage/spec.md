## MODIFIED Requirements

### Requirement: Empty fields are prefilled from the operator's primary providers
An empty field SHALL be filled from the first configured, enabled provider
that answers, walking the operator's order. A field that already holds a
value SHALL NOT be overwritten. The examples field is the one exception: it
is extended rather than skipped, as described in "Example prefill adds new
sentences to the ones already there".

The walk SHALL respect the operator's order **strictly**: a field SHALL NOT
take a lower provider's answer while any provider above it is still
pending, even when the lower one answered first. A lower provider's answer
is used only once every provider above it has failed or answered with
nothing usable.

Fields SHALL be filled **progressively and independently**: each field
SHALL be written as soon as the provider it will use has answered, without
waiting for providers it will not use and without waiting for other fields.
The one ordering dependency is part of speech, because inflections need its
shape and translations and audio are ordered by it. Those fields SHALL
start once part of speech has settled. All other fields SHALL NOT wait for
it.

A lookup that fails SHALL affect only its own field. Every other field
SHALL still be filled.

Every lookup SHALL send the note's part of speech, when set, to the
enrichment service, which orders its own candidates; stabbur SHALL NOT
re-order them. For translations, a `substantiv` note SHALL also send its
gender (from its inflections' article: `en` → `m`, `ei` → `f`, `et` → `n`,
`en/ei` → `m/f`), and the translations step SHALL wait for inflections as
well when that article is not yet known. For translations, the value taken
from the answering provider SHALL be **its leading group** — the first candidate and every immediately following candidate with the same part of speech and gender —
each appended as its own translation row for that language in the
service's order, skipping any whose text is already on the note for that
language. Candidates SHALL NOT be filtered by stabbur on the basis of part
of speech.

*(Operator decision 2026-12-02, `smia-pure-client`: ordering and picking
moved to smia — supersedes stabbur-triage-queues D5's client-side
ordering.)*

For a multiword transcription, when the enrichment service supplies no
assembled whole-phrase value, stabbur SHALL assemble one from each token's
first candidate, joined with a single space, in the service's token order.
A token with no candidate SHALL leave a visible gap in the assembled value
rather than being silently omitted. The field's provenance SHALL record
that the value was assembled rather than looked up.

This supersedes `smia-ipa-multiword-response` decision D2, which forbade
any stabbur-side join. Decision D3 of that change — that an assembled
string is never presented as a real phrase lookup — remains in force and
extends to a prefilled value.

#### Scenario: Every picked sense is prefilled
- **GIVEN** a `substantiv` note `fyr` whose inflections article is `en`, with German as a target language
- **AND** the first German provider returns four masculine candidates followed by a neuter one
- **WHEN** prefill runs
- **THEN** four German translation rows are added, one per flagged candidate, in the service's order
- **AND** the neuter candidate is not added but is still present in the suggestion panel

#### Scenario: A multiword transcription is assembled
- **GIVEN** a two-token expression where one token has two IPA candidates, so the service supplies no assembled value
- **WHEN** prefill runs
- **THEN** the transcription field holds both tokens' first candidates joined by a single space
- **AND** the field's provenance indicates the value was assembled, not looked up

#### Scenario: A gap is visible
- **GIVEN** a two-token expression where one token has no candidate at all
- **WHEN** prefill runs
- **THEN** the assembled value shows a gap marker in that token's position

#### Scenario: A slow unused provider does not hold up a field
- **GIVEN** the first enabled translations provider answers quickly and the third takes ten seconds
- **WHEN** prefill runs
- **THEN** the translation field is filled from the first provider before the third has answered

#### Scenario: A slow field does not hold up other fields
- **GIVEN** every enabled audio provider takes ten seconds
- **WHEN** prefill runs
- **THEN** transcription, translations and examples are filled before audio is

#### Scenario: The top provider wins even when it is slower
- **GIVEN** the first enabled translations provider answers after three seconds and the second answers immediately, both with a value
- **WHEN** prefill runs
- **THEN** the translation field stays empty until the first provider answers, and then holds the first provider's value

#### Scenario: A failing lookup costs only its own field
- **GIVEN** every IPA provider's lookup fails with a server error
- **WHEN** prefill runs on a note with empty transcription, translations and examples
- **THEN** translations and examples are filled, and the transcription field is left empty

