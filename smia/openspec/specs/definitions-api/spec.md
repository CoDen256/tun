# definitions-api Specification

## Purpose

`POST /definitions` looks up a Norwegian word or phrase in a dictionary-type provider (dict.cc, LEXIN, Google's dictionary surface) and returns its equivalents or definitions as flat candidates, following the `lookup-cache` and `candidate-contract` conventions. Split out of `/translations`, which keeps only the machine-translation engines.

## Requirements

### Requirement: Dictionary lookup is its own kind
The system SHALL expose `POST /definitions` accepting `{query, lang_from, lang_to, provider, pos?}` and returning `{provider, headword, candidates: [{entry, definition, pos?, senses?}]}`, plus `GET /definitions/{id}` returning the same payload for a recorded lookup. It SHALL be registered as a kind alongside `inflections`, `ipa`, `tts`, `stt`, `translations`, `examples` and `links`, and SHALL use the shared lookup cache keyed on `(kind, provider, sha256(input))` like every other kind.

`headword` SHALL be the string smia actually looked up: `query` with a leading `å ` and a leading `en`/`ei`/`et` removed. It SHALL be present on every response including an empty one. It is the `parse_query` base every provider of this kind already compares against, so a parenthesised complement is absent from it too (`glad (i)` → `glad`) — the point of the field is that it shows what was looked up, which would be false if it differed from the string the adapters use.

The response SHALL carry its keys in the order `provider`, `headword`, `candidates`, and a candidate its keys in the order `entry`, `definition`, `pos`, `senses`, re-imposed on every way out — a cold call, a cached replay and `GET /definitions/{id}` alike. The cache column is JSONB and preserves no key order.

A lookup that the provider answers with nothing SHALL return `{provider, headword, candidates: []}` — a valid, cacheable negative result, not an error.

#### Scenario: A dictionary lookup
- **WHEN** `/definitions` is called with `{query:"en fyr", lang_from:"nb", lang_to:"en", provider:"dictcc_static"}`
- **THEN** the response carries `headword: "fyr"` and candidates whose keys are drawn from `entry`, `definition`, `pos`, `senses` only

#### Scenario: Word absent from the provider
- **WHEN** `/definitions` is called for a word the named provider has no entry for
- **THEN** the response is `{provider, headword, candidates: []}` with HTTP 200

#### Scenario: Unknown provider is named
- **WHEN** `/definitions` is called with `provider: "bing"`
- **THEN** the response is a 400 naming `bing` as not a `definitions` provider, listing the available ones

### Requirement: A candidate carries entry, definition, a scalar pos and senses
A `/definitions` candidate SHALL carry:

- `definition` — one target-language equivalent, or on a `nb→nb` pair a Norwegian explanation. It SHALL NOT be several alternatives joined by `/`, and SHALL NOT contain a bracketed sense label.
- `entry` — the provider's own source-side term as written (`fyr`, `å stille`, `stille opp (for)`), with any `{…}` and `[…]` annotation groups removed.
- `pos` — when the provider supplies one, a **single** canonical value as a JSON string (a named `candidate-contract` exception).
- `senses` — when non-empty, a list of strings in the notation of Requirement: Senses are one bracket carrying labels and the article.

A `/definitions` candidate SHALL NOT carry `gender`, `context`, `text`, `sense`, `synonyms`, `best` or `pick`. Absent fields SHALL be omitted, never `null` and never `[]`.

#### Scenario: Field vocabulary
- **WHEN** any `/definitions` candidate is returned by any provider
- **THEN** it has a `definition` and an `entry`, its `pos` if present is a JSON string, and it has no `text`, `gender`, `context`, `sense` or `synonyms` key

#### Scenario: One equivalent per candidate
- **WHEN** `dictcc_static` is asked for `rett` (nb→en)
- **THEN** `right` and `straight` are two separate `adjektiv` candidates, and no candidate's `definition` is `right/straight`

### Requirement: Senses are one bracket carrying labels and the article
A `senses` member SHALL be written as an optional `[…]` group followed, when a gender applies, by a space and `{article}`: `[mann / uform. / coll.] {en}`, `[gastr.] {en}`, `{et}`.

Inside the bracket the provider's sense labels, its register/grammar abbreviations and (dict.cc) its subject tags SHALL all appear, joined with ` / `, source-side labels before target-side ones, each set in the provider's own order and deduplicated. The article SHALL be one of `en`, `ei`, `et`, `en/ei`; a source gender mark SHALL be mapped to that vocabulary before it is written and SHALL NOT appear as `m`, `f` or `n`.

A group contributing neither a label nor a gender SHALL contribute no member, and `senses` SHALL be omitted entirely when it would be empty.

This narrows `/tts`'s rule that register labels are dropped: on `/definitions` they are kept, because a register is how a caller tells one equivalent from another.

#### Scenario: Labels and article in one bracket
- **WHEN** `dictcc_static` is asked for `fyr` (nb→en)
- **THEN** one candidate is `{entry:"fyr", definition:"guy", pos:"substantiv", senses:["[mann / uform. / coll.] {en}"]}` and another is `{entry:"fyr", definition:"lighthouse", pos:"substantiv", senses:["[naut.] {et}"]}`

#### Scenario: Gender alone
- **WHEN** `dictcc_static` is asked for `bok` (nb→en)
- **THEN** the `book` candidate's `senses` is `["{en/ei}"]`

#### Scenario: Nothing to say
- **WHEN** a dict.cc entry carries neither a bracket nor a gender mark
- **THEN** the candidate built from it has no `senses` key at all

#### Scenario: Source gender marks never surface
- **WHEN** dict.cc marks an entry `{m}`, `{f}`, `{n}` or `{m/f}`
- **THEN** the `senses` string spells it `{en}`, `{ei}`, `{et}` or `{en/ei}`

### Requirement: dict.cc entries merge by part of speech and definition
For `provider=dictcc_api` and `provider=dictcc_static`, all surviving entries with the same part of speech and the same target word SHALL form **one** candidate. Its `senses` SHALL hold one member per distinct article group among the contributing entries, in first-appearance order, each carrying that group's labels.

This replaces the `(pos, gender, sense)` grouping key and the `/`-joining of target words within a group.

#### Scenario: Same word, two genders, one candidate
- **WHEN** `dictcc_static` is asked for `engelsk` (nb→en), whose dump rows are `engelsk {m} → English` and `engelsk {n} [ubøy.] → English`
- **THEN** exactly one candidate has `definition: "English"`, with `senses: ["{en}", "[ubøy.] {et}"]`

#### Scenario: Same word, two senses, one candidate
- **WHEN** `dictcc_static` is asked for `ball` (nb→en), whose dump rows are `ball {m} [kule] → ball` and `ball {n} [dans] → ball`
- **THEN** exactly one candidate has `definition: "ball"`, with `senses: ["[kule] {en}", "[dans] {et}"]`, and no candidate's `definition` contains a bracket

#### Scenario: Different words stay apart
- **WHEN** `dictcc_static` is asked for `fyr` (nb→en)
- **THEN** `guy` and `lighthouse` are two candidates

### Requirement: dict.cc matches the headword exactly, never a superset
For `provider=dictcc_api` and `provider=dictcc_static`, an entry SHALL contribute only when its source-language side — with every `{…}` and `[…]` group, a leading `å `, a leading `en`/`ei`/`et`, surrounding whitespace, punctuation and letter case removed — **equals** the request's `headword`. An entry whose source side merely contains the headword SHALL NOT contribute.

Particles are significant: `stille` SHALL NOT match `stille opp`, and `stille opp` SHALL NOT match `stille`.

This is deliberately **not** `/tts`'s containment rule (`tts-afterfixes` TA7). The translation of a longer phrase is not a translation of the word inside it.

#### Scenario: Phrases and sentences dropped
- **WHEN** `dictcc_api` is asked for `fyr` (nb→en)
- **THEN** no candidate's `definition` is `Fire away!`, `to catch fire` or `Have you got a light?`

#### Scenario: Supersets are not offered
- **WHEN** `dictcc_api` is asked for `stille` (nb→en)
- **THEN** no candidate's `entry` is `stille om`, `stille opp` or `stille ut`

#### Scenario: Multiword query matches its own entry
- **WHEN** `dictcc_api` is asked for `stille ut` (nb→en)
- **THEN** a candidate whose `definition` is `to feature` is returned, and its `entry` is `stille ut`

### Requirement: lexin answers Norwegian definitions, parentheses ignored in the comparison
`provider=lexin` SHALL support only the `nb→nb` pair; any other pair SHALL be rejected as an unsupported pair (a 4xx caller error). An entry SHALL contribute only when its headword, **with every parenthesised group removed** and then with a leading article or infinitive marker and case removed, equals the request's `headword`. No other partial match SHALL be introduced: the particle remains significant.

Each definition SHALL be one candidate whose `entry` is LEXIN's oppslagsord **as written, parentheses included**, whose `definition` is the definition text, and whose `pos` is LEXIN's word class mapped to the shared vocabulary (`verb_no_partisipp` → `verb`). For nouns the article derived from the entry's inflection line SHALL be written as the `{article}` of a `senses` member, together with the entry's register note (e.g. `uformelt`) as a label in the same bracket.

#### Scenario: Parenthesised complement matches
- **WHEN** `lexin` is asked for `å stille opp` (nb→nb) and LEXIN holds the oppslagsord `stille opp (for)`
- **THEN** a candidate is returned whose `entry` is `stille opp (for)`

#### Scenario: No other partial match
- **WHEN** `lexin` is asked for `å stille opp` (nb→nb)
- **THEN** no candidate's `entry` is `stille`, and no candidate's `entry` is `stille opp noen`

#### Scenario: Fuzzy headwords are dropped
- **WHEN** `lexin` is asked for `fyr` (nb→nb)
- **THEN** no candidate is a definition of `brann`, `fyre`, `fyrstikk` or `ildsfarlig`

#### Scenario: English pair rejected
- **WHEN** `lexin` is asked for `fyr` (nb→en)
- **THEN** the response is the unsupported-pair error

#### Scenario: Upstream refusal is a failure
- **WHEN** LEXIN answers a lookup with `{"err": "Access denied", "error_exist": true}`
- **THEN** the lookup fails as a provider error and the result is not cached as an empty answer

#### Scenario: Requests are paced
- **WHEN** two uncached `lexin` lookups arrive within the configured minimum interval
- **THEN** the second request to LEXIN is delayed until the interval has elapsed

### Requirement: google reads its dictionary surface on the call it already makes
`provider=google` SHALL answer `/definitions` from the same `translate_a/single` request it already issues, with the `dt=bd` and `dt=ss` parameters added and `hl` set to the source language. No new host, no new credential and no second request SHALL be introduced.

For a pair whose target differs from its source, one candidate SHALL be produced per `dict[].entry[]` word: `definition` the word, `pos` its group's label (already the canonical vocabulary), `entry` the group's `base_form`, and `senses` a single member holding that word's `reverse_translation` values joined with ` / ` and prefixed `← ` inside the bracket. Within a group, candidates SHALL be ordered by `score` descending where present, otherwise in Google's order. When `dict[]` is absent the response SHALL carry zero candidates.

For the `nb→nb` pair, one candidate SHALL be produced per `synsets[].entry` group: `definition` the group's synonyms, deduplicated and joined with ` / `, `pos` its group's label, `entry` the group's `base_form`, and no `senses`. Overlapping groups SHALL be kept as Google grouped them.

Norwegian synonyms SHALL NOT appear on a pair whose target is not Norwegian, and no kind SHALL carry a `synonyms` field.

#### Scenario: Dictionary entries on a cross-language pair
- **WHEN** `google` is asked for `lys` (nb→en)
- **THEN** the candidates include `{entry:"lys", definition:"light", pos:"adjektiv", senses:["[← lys / lett]"]}` and `{entry:"lys", definition:"candle", pos:"substantiv", senses:["[← lys]"]}`, and none carries a `synonyms` key

#### Scenario: Part of speech comes from the source word
- **WHEN** `google` is asked for `rett` (nb→en)
- **THEN** candidates carry `pos` values `substantiv`, `adjektiv` and `adverb` with no mapping table applied, because Google returns those labels itself

#### Scenario: No dictionary entry
- **WHEN** `google` is asked for `fyr` (nb→en), for which Google returns no `dict[]`
- **THEN** the response is `{provider:"google", headword:"fyr", candidates: []}` with HTTP 200

#### Scenario: Synonym groups on the monolingual pair
- **WHEN** `google` is asked for `rett` (nb→nb)
- **THEN** two candidates are returned, `{entry:"rett", definition:"rettighet", pos:"substantiv"}` and `{entry:"rett", definition:"matrett", pos:"substantiv"}`

#### Scenario: Synonyms deduplicated within a group
- **WHEN** `google` is asked for `lys` (nb→nb), whose synset group is `["stearinlys","stearinlys"]`
- **THEN** that candidate's `definition` is `stearinlys`

### Requirement: The part-of-speech hint orders definitions and never filters
`/definitions` SHALL accept `pos` holding one of the canonical values. When given, candidates whose `pos` equals it SHALL sort before all others. When it is absent, the part of speech asserted by the query's own text SHALL be used in its place (`å stille` asserts `verb`), as `/tts` and `/inflections` do. No candidate SHALL ever be omitted on account of part of speech, and no `gender` request field SHALL be accepted — the gender hint is the article inside `query`.

Ordering SHALL be applied **after** the cache read, so changing only `pos` never causes a new provider call and is never part of a request's cache identity.

Order, major key first: the `pos` hint; then a `senses` member whose `{article}` matches the article in `query` (`en` matches `en` and `en/ei`; `ei` matches `ei` and `en/ei`; `et` matches `et`); then the provider's own ranking.

#### Scenario: Hint moves matching candidates first
- **WHEN** `dictcc_static` is asked for `stille` (nb→en) with `pos: "verb"`
- **THEN** the first candidate has `pos: "verb"` and the `adjektiv` candidates are still present after it

#### Scenario: No hint, no filtering
- **WHEN** the same lookup is made without `pos`
- **THEN** the response holds the same set of candidates, in the provider's own order

#### Scenario: The text's own signal is read
- **WHEN** `dictcc_static` is asked for `å stille` (nb→en) with no `pos` field
- **THEN** the first candidate has `pos: "verb"`

#### Scenario: Article orders the genders
- **WHEN** `dictcc_static` is asked for `et fyr` (nb→en)
- **THEN** the first candidate's `definition` is `lighthouse`

### Requirement: Candidates of one part of speech are contiguous
Every `/definitions` response SHALL order candidates so that all candidates sharing the same `pos` (absent equals absent) are adjacent. No candidate SHALL carry a `best` or `pick` field: the leading block — the first candidate and every immediately following candidate with the same `pos` — is what an automatic fill takes.

Contiguity SHALL NOT be defined on gender. A merged candidate can carry more than one article in `senses`, so a gender-defined block is not well-formed on this kind.

#### Scenario: Leading block without a hint
- **WHEN** `dictcc_static` is asked for `rett` (nb→en) without `pos`
- **THEN** the `adjektiv` candidates are adjacent, the `substantiv` candidate follows them, and no candidate has a `pick` or `best` key

### Requirement: Citation-form input resolves against the dictionary providers
`POST /definitions` SHALL resolve Norwegian text supplied in citation form — an indefinite article plus noun (`en kalv`, `ei bok`, `et hus`) or the infinitive marker plus verb (`å komme`) — against `dictcc_api`, `dictcc_static` and `lexin`, applying the `norwegian-input` capability's query-variant rules. The article stripped from a noun query SHALL NOT be discarded: it is the gender hint used for ordering.

#### Scenario: Article and infinitive marker
- **WHEN** `dictcc_api` is asked for `å rense` (nb→en)
- **THEN** `verb` candidates `to clean` and `to purify` are returned, and no `to clean up` candidate

### Requirement: ordbokene answers Norwegian definitions on nb→nb only
`provider=ordbokene` SHALL support only the `nb→nb` pair; any other pair SHALL
be rejected as an unsupported pair (a 4xx caller error), as `lexin` is. The
nynorsk dictionary SHALL NOT be reached: no `nn` pair is introduced by this
provider on this or any kind.

It SHALL answer from ordbokene's article API — a search for the headword
followed by one article fetch per returned article id — reading the
`explanation` nodes of each article's definitions.

An article SHALL contribute only when its lemma, with any parenthesised group
removed and then with a leading article or infinitive marker and case removed,
**equals** the request's `headword`. ordbokene resolves inflected forms
server-side and therefore returns articles for other lemmas; those SHALL NOT
contribute. Every homograph article of the matching lemma SHALL contribute.

A `sub_article` node SHALL contribute no candidate: it is a superset of the
headword, which Requirement: dict.cc matches the headword exactly, never a
superset forbids on this kind. Such entries remain available on `/examples`.

#### Scenario: Monolingual pair
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb)
- **THEN** candidates are returned, each with a `definition` in Norwegian

#### Scenario: Other pairs rejected
- **WHEN** `ordbokene` is asked for `fyr` (nb→en)
- **THEN** the response is the unsupported-pair error

#### Scenario: Inflection-resolved lemmas are dropped
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), for which ordbokene also returns the article for `fyre`
- **THEN** no candidate's `entry` is `fyre`

#### Scenario: Inflected query finds nothing
- **WHEN** `ordbokene` is asked for `stilte` (nb→nb)
- **THEN** the response is `{provider:"ordbokene", headword:"stilte", candidates: []}` with HTTP 200

#### Scenario: All homographs contribute
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose lemma `fyr` has three homograph articles
- **THEN** candidates from all three are returned, and no candidate carries a homograph index in any field

#### Scenario: Expressions are not definitions of the word
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose article nests the sub-articles `ta fyr`, `gi fyr` and `i fyr og flamme`
- **THEN** no candidate's `entry` is any of those

### Requirement: An ordbokene candidate is one definition node
For `provider=ordbokene`, a definition node SHALL be one candidate when it
carries at least one explanation of its own, and SHALL be recursed into rather
than emitted when it carries none. This is what makes an article's numbered
senses — and not its grouping wrapper — the candidates.

A node whose only explanation is a part-of-speech switch note (an explanation
naming a part of speech and ending in a colon) SHALL yield no candidate, since
that note is not sense text.

`definition` SHALL be the node's explanations, each with its placeholders
resolved, joined with `; ` and whitespace-collapsed. A placeholder referring
to another article SHALL resolve to that article's **lemma alone**: the
homograph index and definition order ordbokene publishes alongside the
reference SHALL NOT appear in any field. An explanation whose placeholder
count does not match its available substitutions SHALL be dropped; if every
explanation of a node is dropped that way, the node yields no candidate.

A definition whose explanation is only a cross-reference SHALL be kept, with
the referenced lemma as its `definition`.

`entry` SHALL be the article's lemma as written. `pos` SHALL be the scalar
canonical value derived from the article's paradigm tags. Candidates SHALL be
returned with `pos` blocks already contiguous, in ordbokene's own article and
definition order within each block.

#### Scenario: One bruk, one candidate
- **WHEN** `ordbokene` is asked for `stille` (nb→nb), whose verb article holds three numbered senses
- **THEN** three `verb` candidates come from that article, with `definition` values `stanse, stagge; tilfredsstille`, `dempe, lindre` and `stemme`, in that order

#### Scenario: Reference decorations are absent
- **WHEN** that first candidate is returned, and ordbokene publishes its first reference with homograph index 2 and definition order 2
- **THEN** its `definition` is `stanse, stagge; tilfredsstille` with no digits and no parentheses

#### Scenario: Wrapper nodes are not candidates
- **WHEN** `ordbokene` is asked for `stille` (nb→nb)
- **THEN** no candidate has an empty `definition`, and no candidate's `definition` is the concatenation of all three senses

#### Scenario: Flat articles work the same way
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose first article puts its explanation directly under the article body with no wrapper
- **THEN** a candidate with `definition: "mann, kar"` is returned

#### Scenario: Part-of-speech switch notes yield nothing
- **WHEN** an article nests a sub-definition whose only explanation is `brukt som adverb:`
- **THEN** no candidate carries `brukt som adverb` as its `definition`

#### Scenario: Cross-reference definitions are kept
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose second article defines its three senses purely by reference
- **THEN** candidates with `definition` values `ild`, `fyrrom` and `fyringsanlegg` are returned

### Requirement: ordbokene labels and the article come from its published data
For `provider=ordbokene`, `senses` SHALL be at most one member in the
notation of Requirement: Senses are one bracket carrying labels and the
article.

The `{article}` SHALL be derived from the lemma's paradigm tags: a masculine
paradigm gives `en`, a feminine `ei`, a neuter `et`, and a lemma carrying both
a feminine and a masculine paradigm gives `en/ei`. Duplicate paradigms of one
gender SHALL yield one article. A non-noun SHALL yield none.

A `[…]` label SHALL be the leading `… :` prefix of an explanation, read
**after** placeholder resolution and written in ordbokene's own wording. An
abbreviation inside that prefix SHALL be written as the expansion published by
ordbokene's concepts table.

*(Narrowed during implementation, 2026-12-08. This requirement was drafted
with two label sources — the colon prefix, and separately any abbreviation of
class `domain` or `rhetoric`. All 19 such abbreviations found live across 30
words are themselves colon-terminated (`$: strøm av …` with `fys`, `i $:`
with `mus`), so the class-routed branch would never have fired. The concepts
table is still what supplies the expansion; it is no longer consulted for
which text is a label. The scenarios below are unchanged and all still hold.)*

An abbreviation that is not inside such a prefix SHALL remain inline in the
definition text. `senses` SHALL be omitted entirely when it would carry
neither a label nor an article.

#### Scenario: Gender from the paradigm
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb)
- **THEN** the `mann, kar` candidate's `senses` is `["{en}"]` and the lighthouse candidate's is `["{et}"]`

#### Scenario: Two paradigms, one article string
- **WHEN** `ordbokene` is asked for `bok` (nb→nb), whose lemma carries a feminine and a masculine paradigm
- **THEN** the first candidate's `senses` is `["{en/ei}"]`, not two members

#### Scenario: A domain label is lifted out of the text
- **WHEN** `ordbokene` is asked for a word one of whose explanations reads `i medisin: svikt i evnen til å holde på urin og avføring`
- **THEN** that candidate's `definition` is `svikt i evnen til å holde på urin og avføring` and its `senses` carries the label `i medisin`

#### Scenario: Connectives stay in the text
- **WHEN** an explanation uses the abbreviation for `eller` or `jamfør`, whose class is `relation`
- **THEN** that word appears inside the `definition` and not as a label

#### Scenario: Nothing to say
- **WHEN** an ordbokene verb candidate has no domain, rhetoric or prefix label
- **THEN** it has no `senses` key at all

#### Scenario: The ordering layer is unchanged
- **WHEN** `ordbokene` is asked for `et fyr` (nb→nb)
- **THEN** the first candidate is the neuter one, by the same article-ordering rule that serves dict.cc
