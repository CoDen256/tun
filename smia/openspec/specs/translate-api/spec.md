## Purpose

`POST /translations` looks up a translation for a single named provider, following the `lookup-cache` contract. Absorbs hover-translate's `TranslatorFactory`.
## Requirements
### Requirement: Translation lookup returns multiple candidates
`POST /translations` SHALL accept `{text, from, to, provider}` and return `{provider, candidates: [{text, context?}]}`, calling only the named provider. A provider that distinguishes more than one sense/meaning for the input SHALL return one candidate per distinct sense rather than collapsing them into one string or picking one. Nothing a provider returns is discarded: every sense/candidate the provider's raw response actually contains reaches the caller. The response SHALL NOT include a `lang` field (the caller already specifies `to`) and SHALL NOT include transliteration or source-language transcription fields.

#### Scenario: Single-sense provider response
- **WHEN** the named provider returns only one translation with no sense distinction (e.g. DeepL, or Bing via the `translators` package)
- **THEN** the response's `candidates` array contains exactly one entry

#### Scenario: Multi-sense provider response
- **WHEN** the named provider's raw data distinguishes multiple senses for the input (e.g. Norwegian `igjen` meaning both "again" and "back"/"left")
- **THEN** the response's `candidates` array contains one entry per distinct sense

#### Scenario: Same-sense alternatives are joined, not split
- **WHEN** a provider ties more than one translation to the same sense/context (e.g. "back" and "left" both tagged under the same sense)
- **THEN** those translations are joined into a single candidate's `text` with `/` (e.g. `back/left`), not returned as separate candidates

### Requirement: Context field for meaning-specific information
Each candidate's optional `context` field SHALL describe the sense/meaning that candidate's `text` applies to (e.g. a dictionary domain tag, part-of-speech label, or sense gloss), and SHALL be present only when the provider supplies that information for that specific candidate.

#### Scenario: Candidate with contextual meaning data
- **WHEN** a provider ties sense/domain information to a specific group of translations (e.g. Google's part-of-speech-grouped dictionary entries, dict.cc's `[zool.]`-style domain tags)
- **THEN** that candidate's `context` field describes the applicable meaning

#### Scenario: Candidate with no contextual data
- **WHEN** a provider supplies a translation with no accompanying sense/domain information
- **THEN** that candidate omits `context` rather than returning it empty or null

### Requirement: Provider set
`/translations` SHALL be backed by: Google Translate (scrape, ported from `TranslatorFactory`, raw HTTP against the documented internal shape — deliberately not swapped to a wrapper library, to preserve the structured sense/dictionary data it parses), Bing (implemented via the `translators` package rather than a custom scrape), DeepL (official API, via the official `deepl` client), `dictcc_api` (dict.cc's mobile-app backend), and `dictcc_static` (a local import of dict.cc's `NO-EN`/`NO-DE`/`DE-EN` vocabulary dumps). LibreTranslate is not part of the provider set — dropped as unreliable in practice (public mirrors down/blocking, the official instance requiring a paid key) with no legitimate maintained client available to make calling it easier.

#### Scenario: Bing via the translators package
- **WHEN** `provider=bing` is used
- **THEN** the system calls the `translators` package's Bing engine rather than a custom edge-auth-token exchange, and returns its translation

#### Scenario: dictcc_api as a translation provider
- **WHEN** `provider=dictcc_api` is used
- **THEN** the system calls dict.cc's `app_translations.php` backend and returns its translation for the pair, including `context` built from the entry's domain/type tags (e.g. `[zool.]`) when present

#### Scenario: dictcc_static as a translation provider
- **WHEN** `provider=dictcc_static` is used for a language pair covered by the imported dumps (`NO-EN`, `NO-DE`, `DE-EN`)
- **THEN** the system returns the matching lemma-pair translation from the local import, with `context` built from the dataset's part-of-speech/domain-tag columns when present

#### Scenario: dictcc_static has no live-network dependency
- **WHEN** `provider=dictcc_static` is used
- **THEN** the system answers entirely from the local import, with no outbound network call to dict.cc

#### Scenario: libretranslate is no longer a valid provider
- **WHEN** `provider=libretranslate` is requested
- **THEN** the system responds the same as for any other unregistered provider name (unknown-provider error listing the currently available providers), not a special "removed" message

### Requirement: Citation-form input resolves against the dict.cc translation providers
`POST /translations` SHALL resolve Norwegian text supplied in citation form — an indefinite article plus noun (`en kalv`, `ei bok`, `et hus`) or the infinitive marker plus verb (`å komme`) — against the `dictcc_api` and `dictcc_static` providers, not only the bare lemma. Both SHALL apply the `norwegian-input` capability's query-variant rules and merge the results. `dictcc_api` SHALL deduplicate entries by dict.cc entry `id` before grouping by `(pos, gender)`; `dictcc_static` groups the same way. The article stripped from a noun query SHALL NOT be discarded by `dictcc_api`: it is the gender hint used for ordering.

This requirement applies where Norwegian is the **source** language of the pair. The live machine-translation providers (`google`, `bing`, `deepl`) are unaffected: they translate arbitrary text rather than matching a dictionary headword, so an article-bearing phrase already translates correctly and query preparation would change their input without benefit.

No English or German article stripping is specified. `dictcc_api` serves `en` and `de` as source languages, but only their Norwegian-touching side matters to this service and the equivalent surface rules for those languages are not established here.

#### Scenario: An indefinite noun phrase translates via dictcc_static
- **WHEN** `POST /translations` is called with `{text: "et hus", from: "nb", to: "en"}` and `provider=dictcc_static`
- **THEN** the response's `candidates` contains the translations filed under `hus`, rather than being empty

#### Scenario: An infinitive translates via dictcc_api
- **WHEN** `POST /translations` is called with `{text: "å komme", from: "nb", to: "de"}` and `provider=dictcc_api`
- **THEN** the response's `candidates` contains the translations filed under `komme`, rather than being empty

#### Scenario: dictcc_static queries all variants in one statement
- **WHEN** `provider=dictcc_static` is used with a two-variant Norwegian input
- **THEN** the local lookup matches any of the variants without issuing one query per variant

#### Scenario: A phrase whose article belongs to the entry is not lost
- **WHEN** dict.cc has an entry filed under an article-bearing phrase (e.g. `"en gang"` = *once*) and the caller supplies that phrase
- **THEN** that entry's candidate is present in the response, because the unstripped variant is queried

#### Scenario: Both the phrase entry and the bare-word entry survive
- **WHEN** dict.cc has distinct entries for both the article-bearing phrase and the bare word
- **THEN** both appear as separate candidates, each carrying its own `context`, and the system does not pick one

#### Scenario: The context field still reflects what actually matched
- **WHEN** a candidate is produced from a prefix-stripped variant
- **THEN** its `context` is built from the source phrase dict.cc actually matched, so the caller can see which form answered

#### Scenario: Machine-translation providers are unaffected
- **WHEN** `provider=google`, `provider=bing` or `provider=deepl` is used with an article-bearing Norwegian phrase
- **THEN** the provider receives the caller's text unchanged, with no variant fan-out

#### Scenario: Norwegian as the target language is unaffected
- **WHEN** Norwegian is the `to` language rather than the `from` language
- **THEN** no Norwegian query preparation is applied, since the queried text is not Norwegian

#### Scenario: Article and infinitive marker
- **WHEN** `dictcc_api` is asked for `å rense` (nb→en)
- **THEN** one `verb` candidate with text `to clean/to purify` is returned, and no `to clean up` candidate

### Requirement: Part-of-speech hint orders candidates and every candidate carries pos
`POST /translations` SHALL accept `{query, lang_from, lang_to, provider, pos?}`. `pos` holds one of the thirteen canonical values defined in `candidate-contract`. When given, candidates whose `pos` **list contains** it SHALL sort before all others, preserving the provider's order within each partition. No candidate SHALL ever be omitted because of `pos`, and no `gender` request field SHALL be accepted — the gender hint is the article inside `query`. Every candidate for which the provider supplies a part of speech SHALL carry `pos` as a list in that same vocabulary; a provider's own part-of-speech vocabulary SHALL NOT appear in `pos` or as a bracketed tag in `context`. The ordering SHALL be applied after the cache read, so changing only `pos` never causes a new provider call.

#### Scenario: Hint moves matching candidates first
- **WHEN** `dictcc_api` is asked for `stille` (nb→en) with `pos: "verb"`
- **THEN** the first candidate has `pos: "verb"` and the `adjektiv` candidate is still present after it

#### Scenario: No hint, no filtering
- **WHEN** the same lookup is made without `pos`
- **THEN** the response contains the same set of candidates, in the provider's own order

### Requirement: Candidates of one part-of-speech and gender group are contiguous
Every `/translations` response SHALL order candidates so that all candidates sharing the same `pos` and `gender` (absent equals absent) are adjacent, the groups ordered by the provider's ordering rule. No candidate SHALL carry a `best` or `pick` field: the leading group — the first candidate and every immediately following candidate with the same `pos` and `gender` — is what an automatic fill takes.

#### Scenario: Leading group without a hint
- **WHEN** `dictcc_api` is asked for `fyr` (nb→de) without `pos` or `gender`
- **THEN** the four `substantiv`/`m` candidates come first and adjacent, followed by the `n` candidate, and no candidate has a `pick` or `best` key

### Requirement: dictcc_api returns only exact headword matches
For `provider=dictcc_api`, an entry SHALL contribute to the response only when its source-language side, with every `{…}` and `[…]` group, a leading `å `, surrounding whitespace and letter case removed, equals the query with a leading `en`/`ei`/`et`/`å` and case removed. Entries that are sentences, phrases or compounds containing the query SHALL be dropped. This narrows "Nothing a provider returns is discarded" for this provider only.

#### Scenario: Phrases and sentences are dropped
- **WHEN** `dictcc_api` is asked for `fyr` (nb→en)
- **THEN** no candidate's text is `Fire away!`, `to catch fire` or `Have you got a light?`

#### Scenario: Multiword query matches its own entry
- **WHEN** `dictcc_api` is asked for `stille ut` (nb→en)
- **THEN** a candidate whose text is `to feature` is returned

### Requirement: dictcc_api returns one candidate per part of speech, gender and sense
For `provider=dictcc_api`, all surviving entries with the same part of speech, (for nouns) the same gender, and the same Norwegian sense label SHALL form one candidate carrying `pos` (a list), for nouns `gender` as an article (`en`, `ei`, `et` or `en/ei`, read from the entry's `{…}` group and mapped at once: `{m}` → `en`, `{f}` → `ei`, `{n}` → `et`, `{m/f}` → `en/ei`) and display-only, and `sense` when labelled. A candidate's `text` SHALL be its target words joined with `/`, followed — when it has a sense label — by a space and the label in brackets. Register/grammar abbreviations (`uform.`, `ubøy.`, `også fig.` and the like) SHALL NOT count as sense labels. Target-side `{gender}` and `[…]` notes and the register abbreviations SHALL be removed from `text` and carried in `context`. Words within a candidate SHALL be ordered by dict.cc's `vt_usage` descending.

This replaces the `(entry_type, source_phrase)` grouping key for `dictcc_api`.

#### Scenario: Unlabelled same-PoS senses merge, usage-ordered
- **WHEN** `dictcc_api` is asked for `stille` (nb→en)
- **THEN** one candidate has `pos: "adjektiv"` and text `quiet/still/silent`

#### Scenario: Labelled senses are separate candidates
- **WHEN** `dictcc_api` is asked for `fyr` (nb→de)
- **THEN** the `substantiv`/`m` candidates' texts are, in order, `Typ/Kerl [mann]`, `Feuer [brann]`, `Bursche [ung mann]`, `Feuerzeug [fyrtøy]`, and no `{` or `[ugs.]` appears in any text

### Requirement: dictcc_api orders by part of speech, then gender from the article
For `provider=dictcc_api`, candidates SHALL be ordered: those matching the `pos` hint first; then nouns whose gender matches the article in `query` (`en` matches `en` and `en/ei`; `ei` matches `ei` and `en/ei`; `et` matches `et`) — there is no `gender` request field; then by the candidate's highest `vt_usage`; then dict.cc's order.

#### Scenario: Masculine article
- **WHEN** `dictcc_api` is asked for `en fyr` (nb→en)
- **THEN** the first candidate's text is `guy`, with `gender: "m"`, and a `lighthouse` candidate with `gender: "n"` follows

#### Scenario: Neuter article
- **WHEN** `dictcc_api` is asked for `et fyr` (nb→en)
- **THEN** the first candidate's text is `lighthouse`, with `gender: "n"`

### Requirement: dictcc_static follows the dictcc_api rules
`provider=dictcc_static` SHALL apply the same exact-match, gender, (pos, gender, sense) grouping, text, context, hint-ordering and group-contiguity rules as `dictcc_api`, with dump order standing in for `vt_usage`. Its word-class column SHALL map `adj past-p`, `adj pres-p` and `past-p` to `adjektiv`, and SHALL make an `adj adv` row contribute to both an `adjektiv` and an `adverb` candidate. Subject tags SHALL appear only in `context`. This replaces the `(pos, tags)` grouping key.

#### Scenario: Static matches the API's shape
- **WHEN** `dictcc_static` is asked for `fyr` (nb→de) with `pos: "substantiv"`
- **THEN** it returns separate `substantiv`/`m` candidates `Typ/Kerl [mann]`, `Feuer [brann]`, `Bursche [ung mann]`, `Feuerzeug [fyrtøy]` (in dump order) and a `Leuchtturm` `n` candidate, and no text contains `{` or `[ugs.]`

#### Scenario: Gender, not a subject tag, separates the senses
- **WHEN** `dictcc_static` is asked for `et fyr` (nb→en)
- **THEN** the first candidate is `lighthouse` with `gender: "n"`, and `naut.` appears only in its `context`

### Requirement: Machine-translation providers return one unlabelled candidate
`google`, `bing` and `deepl` SHALL each return exactly one candidate,
carrying the engine's rendering as `text` and the engine's name as
`context`, with no `pos`, `gender` or `sense`. Both hints SHALL be
accepted and SHALL change nothing.

#### Scenario: One candidate, no linguistic metadata
- **WHEN** `/translations` is called with `provider=google`
- **THEN** the response holds one candidate whose only keys are `text` and `context`, and `context` names Google Translate

#### Scenario: Hints are inert
- **WHEN** the same request is repeated with `pos` and `gender` set
- **THEN** the response body is unchanged and neither field appears in it

### Requirement: lexin answers only Norwegian definitions, exact headword, with pos and gender
`provider=lexin` SHALL support only the `nb→nb` pair; `nb→en` SHALL be rejected as an unsupported pair. An entry SHALL contribute only when its headword equals the query with a leading article or infinitive marker and case removed. Each definition SHALL be one candidate carrying `pos` (LEXIN's word class mapped to the shared vocabulary, `verb_no_partisipp` → `verb`) and, for nouns, `gender` as an article derived from the entry's inflection line (leading `en` → `en`, `ei` → `ei`, `ei (en)` → `en/ei`, `et` → `et`; otherwise the definite singular ending: `-et` → `et`, `-a` → `ei`, `-en` → `en`). The register note (e.g. `uformelt`) SHALL be carried in `context`. Candidates SHALL be ordered by contiguous (pos, gender) groups: hint match, then a gender matching the article in `query`, then LEXIN's order.

#### Scenario: Fuzzy headwords are dropped
- **WHEN** `lexin` is asked for `fyr` (nb→nb)
- **THEN** no candidate's text is a definition of `brann`, `fyre`, `fyrstikk` or `ildsfarlig`

#### Scenario: Gender from the inflection line
- **WHEN** `lexin` is asked for `et fyr` (nb→nb)
- **THEN** the first candidate is the lighthouse definition with `gender: "n"`

#### Scenario: English pair removed
- **WHEN** `lexin` is asked for `fyr` (nb→en)
- **THEN** the response is the unsupported-pair error

#### Scenario: Unsupported pair
- **WHEN** `provider=lexin` is used with `from=nb`, `to=de`
- **THEN** the request fails as an unsupported pair and no candidates are returned

#### Scenario: Upstream refusal is a failure
- **WHEN** LEXIN answers a lookup with `{"err": "Access denied", "error_exist": true}`
- **THEN** the lookup fails as a provider error and the result is not cached as an empty answer

#### Scenario: Requests are paced
- **WHEN** two uncached `lexin` lookups arrive within the configured minimum interval
- **THEN** the second request to LEXIN is delayed until the interval has elapsed
