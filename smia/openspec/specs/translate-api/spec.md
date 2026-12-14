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
`/translations` SHALL be backed by: Google Translate (scrape, ported from `TranslatorFactory`, raw HTTP against the documented internal shape — deliberately not swapped to a wrapper library, to preserve the structured sense/dictionary data it parses), Bing (implemented via the `translators` package rather than a custom scrape), and DeepL (official API, via the official `deepl` client). The dictionary providers (`dictcc_api`, `dictcc_static`, `lexin`) were moved to `/definitions` by `definitions-split`. LibreTranslate is not part of the provider set — dropped as unreliable in practice (public mirrors down/blocking, the official instance requiring a paid key) with no legitimate maintained client available to make calling it easier.

#### Scenario: Bing via the translators package
- **WHEN** `provider=bing` is used
- **THEN** the system calls the `translators` package's Bing engine rather than a custom edge-auth-token exchange, and returns its translation

#### Scenario: libretranslate is no longer a valid provider
- **WHEN** `provider=libretranslate` is requested
- **THEN** the system responds the same as for any other unregistered provider name (unknown-provider error listing the currently available providers), not a special "removed" message

### Requirement: Machine-translation providers return one unlabelled candidate
`POST /translations` SHALL accept `{query, lang_from, lang_to, provider}` and SHALL be served by `google`, `bing` and `deepl` only. Each SHALL return exactly one candidate whose **only** key is `text`, carrying the engine's rendering.

A candidate SHALL NOT carry `context`, `pos`, `gender`, `sense` or `senses`. The engine is named by the required top-level `provider` field; repeating it on the candidate is redundant, and the reason a caller needed it — telling a machine rendering apart from a dictionary sense — is now carried by the endpoint itself (`definitions-api`).

`POST /translations` SHALL NOT accept a `pos` field: with exactly one candidate there is nothing to order. A request carrying one SHALL be rejected as a malformed body, not silently ignored.

*(This reverses the earlier rule that the engine's name is carried as `context` and that both hints are accepted and inert.)*

#### Scenario: One candidate, one key
- **WHEN** `/translations` is called with `{query:"jeg er sulten", lang_from:"nb", lang_to:"en", provider:"google"}`
- **THEN** the response is `{provider:"google", candidates:[{text:"I am hungry"}]}` and the candidate has no other key

#### Scenario: Free text is accepted
- **WHEN** `/translations` is called with a multi-sentence `query`
- **THEN** it is translated and returned as one candidate

#### Scenario: The pos hint is refused
- **WHEN** `/translations` is called with a `pos` field
- **THEN** the response is a 400

#### Scenario: Dictionary providers are not available here
- **WHEN** `/translations` is called with `provider: "dictcc_api"`, `"dictcc_static"` or `"lexin"`
- **THEN** the response is a 400 naming that provider as unknown for this kind and listing `bing`, `deepl`, `google`
