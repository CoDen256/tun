# Spec Delta — definitions-api

Builds on `definitions-split`'s and `ordbokene-definitions`' versions of this
capability, both unarchived. The candidate becomes one sense (SE2), and
ordbokene's senses carry their examples (SE6). The other providers' content
rules are pending the provider walk. Until then they keep their content and
only take on the new field shape.

## MODIFIED Requirements

### Requirement: A candidate carries entry, definition, a scalar pos and senses
*(Renamed in substance. A candidate is now one sense: senses-and-expressions SE2.)*

A `/definitions` candidate SHALL be one sense of the looked-up word and SHALL carry:

- **`entry`**: the provider's own source-side term as written, with any `{…}` and `[…]` annotation groups removed.
- **`pos`**: when the provider supplies one, a single canonical value as a JSON string.
- **`gender`**: on a noun sense whose gender the provider supplies, a single article string, one of `en`, `ei`, `et`, `en/ei`. A source gender mark SHALL be mapped to that vocabulary and SHALL NOT appear as `m`, `f` or `n`.
- **`labels`**: when non-empty, a list of plain strings without brackets. These are the provider's sense labels, register and grammar abbreviations and subject tags, source-side labels before target-side ones, each set in the provider's own order and deduplicated.
- **`definitions`**: an object keyed by language code (`nb`, `en`, `de`). Each value is one string explaining or rendering this sense in that language. A provider SHALL fill only the languages it holds for this sense, and a value SHALL NOT be several alternatives of different senses joined by `/`.
- **`examples`**: when the provider files examples under this sense, a list of objects keyed by language code. `nb` is always present. `en` or `de` appears only when the source itself aligns a translation of that example. Examples SHALL be in source order.

A candidate SHALL carry `definitions`, `examples` or both. A sense with neither SHALL NOT be emitted.

A candidate SHALL NOT carry `definition`, `senses`, `context`, `text`, `sense`, `synonyms`, `best` or `pick`. Absent fields SHALL be omitted, never `null` and never `[]`.

The candidate's keys SHALL be in the order `entry`, `pos`, `gender`, `labels`, `definitions`, `examples`, re-imposed on every way out: a cold call, a cached replay and `GET /definitions/{id}` alike.

Text SHALL be returned as the source writes it. No capitalisation is added and no final punctuation is added. Whitespace is collapsed.

#### Scenario: Field vocabulary
- **WHEN** any `/definitions` candidate is returned by any provider
- **THEN** its keys are drawn from `entry`, `pos`, `gender`, `labels`, `definitions`, `examples` only, `pos` and `gender` if present are JSON strings, and `definitions` if present is an object whose keys are language codes

#### Scenario: No bracket notation survives
- **WHEN** `dictcc_static` is asked for `fyr` (nb→en)
- **THEN** no candidate has a `senses` key, the `guy` candidate has `gender: "en"` and `labels` containing `uform.`, and no `labels` member contains `[`, `]`, `{` or `}`

#### Scenario: Examples are objects keyed by language
- **WHEN** `ordbokene` is asked for `stille` (nb→nb)
- **THEN** every member of every `examples` list is an object with an `nb` string

#### Scenario: Source casing is kept
- **WHEN** `ordbokene` is asked for `ta` (nb→nb)
- **THEN** an example `{nb: "ta tauet"}` is returned, not `Ta tauet.`

### Requirement: Senses are one bracket carrying labels and the article
*(Superseded by SE2: the article is `gender` and the labels are `labels`, two fields.)*

The notation `[…] {article}` SHALL NOT be produced by any provider on this kind. What it carried SHALL be split as follows: the article becomes the candidate's `gender`, and the bracket members become `labels`. This narrows `/tts`'s rule that register labels are dropped, exactly as before: on `/definitions` they are kept.

#### Scenario: Labels and article as fields
- **WHEN** `dictcc_static` is asked for `fyr` (nb→en)
- **THEN** one candidate is `{entry:"fyr", pos:"substantiv", gender:"en", labels:["mann","uform.","coll."], definitions:{en:"guy"}}`

#### Scenario: Gender alone
- **WHEN** `dictcc_static` is asked for `bok` (nb→en)
- **THEN** the `book` candidate has `gender: "en/ei"` and no `labels` key

### Requirement: dict.cc entries merge by part of speech and definition
*(Restated for the scalar `gender`. Pending the dict.cc step of the design walk, which may change it further.)*

For `provider=dictcc_api` and `provider=dictcc_static`, all surviving entries with the same part of speech, the same gender and the same target word SHALL form one candidate, whose `labels` are the union of the contributing entries' labels in first-appearance order. Entries that differ in gender SHALL be separate candidates.

#### Scenario: Same word, two genders, two senses
- **WHEN** `dictcc_static` is asked for `engelsk` (nb→en), whose dump rows are `engelsk {m} → English` and `engelsk {n} [ubøy.] → English`
- **THEN** one candidate has `gender: "en"` and one has `gender: "et"` with `labels: ["ubøy."]`, both with `definitions: {en: "English"}`

### Requirement: An ordbokene candidate is one definition node
*(Amended by SE6: candidates carry their examples, and a PoS-switch note now yields its own sense.)*

For `provider=ordbokene`, a definition node SHALL be one candidate when it carries at least one explanation of its own, and SHALL be recursed into rather than emitted when it carries none.

`definitions.nb` SHALL be the node's explanations, each with its placeholders resolved, joined with `; ` and whitespace-collapsed, under the existing rules:
- A reference resolves to the referenced lemma alone.
- An explanation with a placeholder count mismatch is dropped.
- A node whose every explanation is dropped yields no candidate.
- A definition that is only a cross-reference is kept, with the referenced lemma as its `definitions.nb`.

`examples` SHALL be the `example` nodes directly under that definition node, each `{nb: …}`, with the quote's placeholders filled in order from its own items. An example whose placeholder count does not match is skipped.

A sub-node whose only explanation is a part-of-speech switch note (`brukt som adverb:`, `brukt som substantiv:`, `brukt som adjektiv:`, or the same with the part of speech as an abbreviation) SHALL yield its own candidate:
- `pos` is the part of speech the note names.
- `definitions` is the enclosing node's.
- `examples` are the sub-node's examples.
- It is placed directly after the enclosing node's candidate.

The note text itself SHALL appear in no field.

`entry` SHALL be the article's lemma as written. `pos` SHALL be the scalar canonical value derived from the article's paradigm tags. Candidates SHALL be returned with `pos` blocks contiguous, in ordbokene's own article and definition order within each block. A `sub_article` SHALL contribute no candidate on this kind (it is served on `/expressions`).

#### Scenario: Senses carry their examples
- **WHEN** `ordbokene` is asked for `stille` (nb→nb)
- **THEN** a `verb` candidate has `definitions: {nb: "legge fram"}` and `examples` `[{nb:"stille et spørsmål"}, {nb:"stille betingelser"}, {nb:"legen har stilt en diagnose"}]`

#### Scenario: A sense without examples is still a candidate
- **WHEN** `ordbokene` is asked for `ta` (nb→nb)
- **THEN** 21 or more `verb` candidates are returned, and at least one of them has `definitions` and no `examples` key

#### Scenario: Used as adverb is its own sense
- **WHEN** `ordbokene` is asked for `stille` (nb→nb)
- **THEN** there is an `adjektiv` candidate and an `adverb` candidate, both with `definitions: {nb: "uten bråk og uro; lydløs"}`, the adverb one's `examples` containing `{nb: "snøen falt tett og stille"}`, and no field anywhere contains `brukt som`

#### Scenario: Gender and label as fields
- **WHEN** `ordbokene` is asked for `stille` (nb→nb)
- **THEN** a `substantiv` candidate has `gender: "et"`, `labels: ["i norsk folkemusikk"]`, `definitions: {nb: "måte å stemme en fele på"}` and `examples: [{nb: "slåtten går på et spesielt stille"}]`

#### Scenario: Expressions are not definitions of the word
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose article nests the sub-articles `ta fyr`, `gi fyr` and `i fyr og flamme`
- **THEN** no candidate's `entry` is any of those

### Requirement: ordbokene labels and the article come from its published data
*(Amended by SE2/SE6: the same derivation, emitted as `gender` and `labels`.)*

For `provider=ordbokene`, `gender` SHALL be derived from the lemma's paradigm tags:
- a masculine paradigm gives `en`
- a feminine paradigm gives `ei`
- a neuter paradigm gives `et`
- a lemma carrying both a feminine and a masculine paradigm gives `en/ei`

A non-noun SHALL carry no `gender`.

A label SHALL be the leading `… :` prefix of an explanation, read after placeholder resolution, written in ordbokene's own wording without the colon, with abbreviations expanded from ordbokene's concepts table. It SHALL be a member of `labels` and SHALL NOT remain in `definitions.nb`. An abbreviation that is not inside such a prefix SHALL remain inline in the definition text.

#### Scenario: Gender from the paradigm
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb)
- **THEN** the `mann, kar` candidate has `gender: "en"` and the lighthouse candidate has `gender: "et"`

#### Scenario: Two paradigms, one article string
- **WHEN** `ordbokene` is asked for `bok` (nb→nb)
- **THEN** the first candidate has `gender: "en/ei"`

#### Scenario: The ordering layer is unchanged
- **WHEN** `ordbokene` is asked for `et fyr` (nb→nb)
- **THEN** the first candidate has `gender: "et"`
