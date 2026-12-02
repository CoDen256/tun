## MODIFIED Requirements

### Requirement: Translation candidates are tagged by language and always add a row
The system SHALL query each of the operator's configured target languages
using **that language's own provider order**. The translations sheet SHALL be
grouped **by provider only**: one box per provider, in the order the
providers first appear across the configured languages, each box listing that
provider's candidates for **every target language it is enabled for** and
naming those languages in its header. Within a box, candidates SHALL be
grouped by language in the operator's target-language order. Every candidate
SHALL carry a tag naming its language. Target languages come only from
Settings, which keeps its own per-language ordering lists. The sheet SHALL
NOT offer its own control for adding a language.

*(Operator decision, 2026-11-23, superseding stabbur-editor-fixes D4's
per-language grouping in the SHEET: one provider, one box, languages inside
it. D4's per-language provider ORDER and its per-language lists in Settings
are unchanged.)*

Each candidate the enrichment service returns SHALL be offered as exactly
one row showing its full `text`, in the service's order, never split on `/`
or any other separator. Each row SHALL show the candidate's part of speech
as a badge using the note editor's part-of-speech abbreviations, with the
noun gender inside the badge when the candidate carries one (`subst · m`),
highlighted when it equals the note's part of speech; and SHALL show the
candidate's `context`, when present, as secondary text. No row SHALL be
marked as the service's preferred or "best" candidate.

*(Operator decision, 2026-12-02, `smia-pure-client`: smia's candidates are
units — superseding stabbur-editor-fixes D9's slash-splitting.)*

Using a translation candidate SHALL always add a new translation row with
that candidate's language and text. It SHALL NEVER extend an existing row's
text. No merge-mode preference exists.

#### Scenario: Candidates carry their language
- **GIVEN** Settings lists target languages en and de
- **WHEN** the operator opens the translations sheet
- **THEN** each provider has exactly one box, its header names en and de, and its rows are tagged with the language each belongs to

#### Scenario: A provider enabled for one language only
- **GIVEN** `google` is enabled for en and switched off for de
- **WHEN** the operator opens the translations sheet
- **THEN** google's box names only en and lists no de candidate

#### Scenario: A language with no provider
- **GIVEN** no provider is enabled for de
- **WHEN** the operator opens the translations sheet
- **THEN** the sheet says so and names de, rather than showing an empty group

#### Scenario: Using a second translation for the same language
- **WHEN** the note already has the English translation "get going" and the operator uses the English candidate "get under way"
- **THEN** a second English row "get under way" is added and the first row still reads exactly "get going"

#### Scenario: A candidate is one row, never split
- **WHEN** a provider's English candidate is `quiet/still/silent`
- **THEN** the sheet offers one row reading `quiet/still/silent`, and using it adds one English translation row with exactly that text

#### Scenario: Senses arrive as separate rows
- **WHEN** a provider returns `Typ/Kerl [mann]` and `Feuer [brann]` as two German candidates
- **THEN** the sheet shows two rows, and using each adds its own German translation row with the sense label included

#### Scenario: Gender in the badge
- **WHEN** a candidate has `pos: substantiv` and `gender: m`
- **THEN** its badge reads the noun abbreviation followed by `m`

