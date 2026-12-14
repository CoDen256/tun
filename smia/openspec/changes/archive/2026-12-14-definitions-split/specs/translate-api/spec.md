# Spec Delta — translate-api

## MODIFIED Requirements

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

## REMOVED Requirements

### Requirement: Part-of-speech hint orders candidates and every candidate carries pos
**Reason**: Moved to `definitions-api`. The providers that return several candidates with parts of speech all left this kind; the three that remain return one unlabelled candidate each, so there is nothing to order and no `pos` to carry.
**Migration**: Call `POST /definitions` with the same `pos` field.

### Requirement: Candidates of one part-of-speech and gender group are contiguous
**Reason**: Moved to `definitions-api` and narrowed there to `pos` blocks only. On `/translations` there is exactly one candidate, so contiguity is vacuous.
**Migration**: On `/definitions`, take the first candidate and every following one with the same `pos`. Do not group on gender — a merged candidate can carry more than one article.

### Requirement: dictcc_api returns only exact headword matches
**Reason**: `dictcc_api` is no longer a `/translations` provider. The rule itself survives unchanged in `definitions-api` (Requirement: dict.cc matches the headword exactly, never a superset), extended to `dictcc_static` in the same requirement.
**Migration**: Call `POST /definitions` with `provider: "dictcc_api"`.

### Requirement: dictcc_api returns one candidate per part of speech, gender and sense
**Reason**: `dictcc_api` left this kind, and the grouping key itself is replaced: entries now merge by `(pos, definition)` with the readings stacking up in `senses`, so `engelsk` no longer returns two candidates both saying `English` and no sense label is written inside the text string.
**Migration**: Call `POST /definitions`. Read `definition` instead of `text`; stop splitting `[sense]` out of it and read the `senses` list; read the article from the `{…}` in a `senses` member instead of from `gender`; read register labels and subject tags from the same bracket instead of from `context`.

### Requirement: dictcc_api orders by part of speech, then gender from the article
**Reason**: Moved to `definitions-api`. Its scenario asserting a `gender` request field was already wrong under D2b (there is no such field) and is not carried over.
**Migration**: Express the gender hint as the article inside `query` (`et fyr`), as `/definitions` specifies.

### Requirement: dictcc_static follows the dictcc_api rules
**Reason**: `dictcc_static` left this kind. The "same code, only the row source differs" rule holds on `/definitions`, where both providers are specified by the same requirements rather than by one deferring to the other.
**Migration**: Call `POST /definitions` with `provider: "dictcc_static"`.

### Requirement: lexin answers only Norwegian definitions, exact headword, with pos and gender
**Reason**: `lexin` left this kind. The rule survives in `definitions-api` with two changes: parenthesised groups are stripped from LEXIN's oppslagsord before the comparison, and the article and register note are written into `senses` instead of `gender` and `context`.
**Migration**: Call `POST /definitions` with `provider: "lexin"` and `lang_to: "nb"`.

### Requirement: Citation-form input resolves against the dict.cc translation providers
**Reason**: Moved to `definitions-api`. The machine-translation providers it already excluded are now all that remains on this kind, so nothing on `/translations` does citation-form resolution.
**Migration**: Call `POST /definitions`, which applies the same `norwegian-input` query-variant rules.
