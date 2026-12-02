## ADDED Requirements

### Requirement: Part-of-speech hint orders candidates and every candidate carries pos
`POST /translations` SHALL accept an optional `pos` field whose value is one of `substantiv`, `adjektiv`, `verb`, `adverb`, `preposisjon`, `konjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `subjunksjon`. When given, candidates whose `pos` equals it SHALL sort before all others, preserving the provider's order within each partition. No candidate SHALL ever be omitted because of `pos`. Every candidate for which the provider supplies a part of speech SHALL carry a `pos` field in that same vocabulary; a provider's own part-of-speech vocabulary SHALL NOT appear in `pos` or as a bracketed tag in `context`. The ordering SHALL be applied after the cache read, so changing only `pos` never causes a new provider call.

#### Scenario: Hint moves matching candidates first
- **WHEN** `dictcc_api` is asked for `stille` (nb→en) with `pos: "verb"`
- **THEN** the first candidate has `pos: "verb"` and the `adjektiv` candidate is still present after it

#### Scenario: No hint, no filtering
- **WHEN** the same lookup is made without `pos`
- **THEN** the response contains the same set of candidates, in the provider's own order

### Requirement: Exactly one best candidate
Every non-empty `/translations` response SHALL mark exactly one candidate with `best: true` — the first candidate after ordering. No other candidate SHALL carry `best`. An empty response SHALL contain no `best` candidate.

#### Scenario: Best is first
- **WHEN** any provider returns one or more candidates
- **THEN** exactly one candidate has `best: true` and it is the first in the array

### Requirement: dictcc_api returns only exact headword matches
For `provider=dictcc_api`, an entry SHALL contribute to the response only when its source-language side, with every `{…}` and `[…]` group, a leading `å `, surrounding whitespace and letter case removed, equals the query with a leading `en`/`ei`/`et`/`å` and case removed. Entries that are sentences, phrases or compounds containing the query SHALL be dropped. This narrows "Nothing a provider returns is discarded" for this provider only.

#### Scenario: Phrases and sentences are dropped
- **WHEN** `dictcc_api` is asked for `fyr` (nb→en)
- **THEN** no candidate's text is `Fire away!`, `to catch fire` or `Have you got a light?`

#### Scenario: Multiword query matches its own entry
- **WHEN** `dictcc_api` is asked for `stille ut` (nb→en)
- **THEN** a candidate whose text is `to feature` is returned

### Requirement: dictcc_api groups by part of speech and gender
For `provider=dictcc_api`, all surviving entries with the same part of speech and (for nouns) the same gender SHALL form one candidate carrying `pos` and, for nouns, `gender` (`m`, `f`, `n` or `m/f`, read from the entry's `{…}` group). Within a candidate, target words sharing the same Norwegian sense label SHALL be joined with `/` followed by the label in brackets; label groups SHALL be joined with ` · `; a group with no label SHALL have no bracket. Register/grammar abbreviations (`uform.`, `ubøy.`, `også fig.` and the like) SHALL NOT count as sense labels. Target-side `{gender}` and `[…]` notes and the register abbreviations SHALL be removed from `text` and carried in `context`. Words and groups SHALL be ordered by dict.cc's `vt_usage` descending.

This replaces the `(entry_type, source_phrase)` grouping key for `dictcc_api`.

#### Scenario: Same-PoS adjective senses merge, usage-ordered
- **WHEN** `dictcc_api` is asked for `stille` (nb→en)
- **THEN** one candidate has `pos: "adjektiv"` and text `quiet/still/silent`

#### Scenario: Senses grouped with labels kept
- **WHEN** `dictcc_api` is asked for `fyr` (nb→de)
- **THEN** the `substantiv`/`m` candidate's text is `Typ/Kerl [mann] · Feuer [brann] · Bursche [ung mann] · Feuerzeug [fyrtøy]`, and no `{` or `[ugs.]` appears in it

### Requirement: dictcc_api orders by part of speech, then gender from the article
For `provider=dictcc_api`, candidates SHALL be ordered: those matching the `pos` hint first; then nouns whose gender matches the query's article (`en` → `m` or `m/f`; `ei` → `f` or `m/f`; `et` → `n`); then by the candidate's highest `vt_usage`; then dict.cc's order.

#### Scenario: Masculine article
- **WHEN** `dictcc_api` is asked for `en fyr` (nb→en)
- **THEN** the best candidate's text is `guy`, with `gender: "m"`, and a `lighthouse` candidate follows

#### Scenario: Neuter article
- **WHEN** `dictcc_api` is asked for `et fyr` (nb→en)
- **THEN** the best candidate's text is `lighthouse`, with `gender: "n"`

## MODIFIED Requirements

### Requirement: Citation-form input resolves against the dict.cc translation providers
`POST /translations` SHALL resolve Norwegian text supplied in citation form — an indefinite article plus noun (`en kalv`, `ei bok`, `et hus`) or the infinitive marker plus verb (`å komme`) — against the `dictcc_api` and `dictcc_static` providers, not only the bare lemma. Both SHALL apply the `norwegian-input` capability's query-variant rules and merge the results. `dictcc_api` SHALL deduplicate entries by dict.cc entry `id` before grouping by `(pos, gender)`; `dictcc_static` keeps its `(pos, tags)` grouping key. The article stripped from a noun query SHALL NOT be discarded by `dictcc_api`: it is the gender hint used for ordering.

This requirement applies where Norwegian is the **source** language of the pair. The live machine-translation providers (`google`, `bing`, `deepl`) are unaffected: they translate arbitrary text rather than matching a dictionary headword, so an article-bearing phrase already translates correctly and query preparation would change their input without benefit.

No English or German article stripping is specified. `dictcc_api` serves `en` and `de` as source languages, but only their Norwegian-touching side matters to this service and the equivalent surface rules for those languages are not established here.

#### Scenario: Article and infinitive marker
- **WHEN** `dictcc_api` is asked for `å rense` (nb→en)
- **THEN** one `verb` candidate with text `to clean/to purify` is returned, and no `to clean up` candidate
