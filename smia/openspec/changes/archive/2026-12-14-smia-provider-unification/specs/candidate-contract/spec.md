# Spec Delta — candidate-contract

## Purpose

The conventions every smia lookup kind shares: one request vocabulary, part of speech carried as structured data, an optional part-of-speech hint that only orders, and smia ordering candidates so the first one is the one to take — so callers never parse, map or guess.

## ADDED Requirements

### Requirement: Every kind takes the same request vocabulary
The identifying field of every lookup SHALL be named `query` — the caller's text as written. `/translations` SHALL name its languages `lang_from` and `lang_to`; every other kind SHALL name its single language `lang`. (Both renames are **BREAKING**: `query` replaces `text` on `/translations`, `/ipa`, `/tts` and `/examples` and `word` on `/inflections`; `lang_from`/`lang_to` replace `from`/`to`.)

No kind SHALL accept a `gender` request field. A gender hint reaches smia as the **article inside `query`** (`en fyr`, `ei bok`, `et lys`), which smia reads and strips itself — the caller passes the note's text or lemma and thinks about nothing.

#### Scenario: One field name across kinds
- **WHEN** any lookup kind is called
- **THEN** its identifying field is `query`, and no request carries `text`, `word` or `gender`

#### Scenario: Gender arrives as an article
- **WHEN** `/translations` is called with `query: "et fyr"`
- **THEN** the neuter senses are ordered first, and the request carries no `gender` field

### Requirement: Part of speech is a structured canonical list
A candidate SHALL carry `pos` as a **list** of the canonical values `substantiv`, `verb`, `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk` — one vocabulary, identical in smia and stabbur, for every kind and every provider. A list is used even when it holds one value, so a caller has one code path; `pos` SHALL be omitted entirely when the provider attributes no part of speech, never emitted as an empty list. A provider's own vocabulary SHALL be mapped inside smia and SHALL NOT leak. No candidate SHALL encode part of speech only inside another string field.

#### Scenario: Source tag mapped into a list
- **WHEN** a provider's source marks an entry `noun`
- **THEN** the candidate carries `pos: ["substantiv"]`

#### Scenario: One answer serving several parts of speech
- **WHEN** `/ipa` merges one transcription that serves a verb and a noun, or `/tts` returns one recording listed by adverb, adjective and noun entries
- **THEN** that candidate's `pos` holds every one of those values

#### Scenario: A part of speech outside the vocabulary
- **WHEN** a provider's source marks an entry with a class the vocabulary has no value for
- **THEN** the candidate omits `pos`, rather than carrying the provider's own string

### Requirement: Gender is display-only, spelled as an article
A candidate describing a Norwegian noun MAY carry `gender` as a **list of articles**, each element one of `en`, `ei`, `et`, or `en/ei` when a single entry takes either — the same list shape `pos` uses, for the same reason (one answer can serve several entries, and a caller must not branch on the shape). A single-gender candidate carries a one-element list; a candidate whose contributing entries disagree carries one element each. It is display-only: callers show it, joining with ` / ` for display, and SHALL NOT group, filter or re-order on it. smia MAY order on gender internally. No kind SHALL report gender as `m`/`f`/`n`, and no kind SHALL report it as a pre-joined string.

#### Scenario: One gender vocabulary
- **WHEN** any candidate reports a gender
- **THEN** it is a list, and every element is one of `en`, `ei`, `et`, `en/ei`

#### Scenario: Disagreeing entries are elements, not a joined string
- **WHEN** one recording is filed under both a masculine and a neuter entry of the same word
- **THEN** its `gender` is `["en", "et"]`, and no field holds the string `en / et`

#### Scenario: Shown with the part of speech
- **WHEN** a caller renders a noun candidate's part-of-speech badge
- **THEN** the article appears in the badge beside `substantiv`'s abbreviation

### Requirement: An optional pos hint orders candidates and never filters them
Every kind SHALL accept an optional `pos` request field holding one canonical value. When present, candidates whose `pos` list contains it SHALL be ordered ahead of others according to the kind's ranking rules. The set of candidates returned SHALL be identical with and without the hint; only their order may differ.

Ordering SHALL be applied **after** the lookup cache is read, so that the cached payload is the provider's unordered answer and a different hint never re-reaches the provider. The hint SHALL NOT be part of the request's cache identity.

#### Scenario: Same candidates either way
- **WHEN** the same request is sent with `pos: "adjektiv"` and without `pos`
- **THEN** both responses contain the same candidates, possibly in a different order

#### Scenario: A second hint does not re-reach the provider
- **GIVEN** a query already answered and cached with one hint
- **WHEN** the same query is sent with a different hint
- **THEN** the answer is re-ordered from the cached payload and no provider request is made

#### Scenario: Unknown hint value
- **WHEN** a request carries `pos` outside the canonical values
- **THEN** the request is rejected with a client error

### Requirement: Order is the only priority; no candidate is flagged best
Candidates SHALL be returned in smia's priority order, and a caller that takes one value SHALL take the first suitable candidate. No candidate SHALL carry a `best` or `pick` field.

#### Scenario: No best flag
- **WHEN** any kind returns candidates
- **THEN** none carries a `best` or `pick` field

### Requirement: Alternatives join with a slash, explanations with a semicolon
Where a candidate field holds several values of the same kind — spelling variants, same-sense translations, the senses one answer serves — they SHALL be joined with ` / `. Where it holds separate explanations or definitions, they SHALL be joined with `; `. No kind SHALL invent a third separator.

#### Scenario: Senses of one recording
- **WHEN** one `/tts` recording serves three labelled senses
- **THEN** its `sense` joins them with ` / `

#### Scenario: Several explanations of one definition
- **WHEN** an `/examples` candidate's definition has several explanations
- **THEN** its `sense` joins them with `; `

### Requirement: Every kind answers with a flat candidate list
A lookup SHALL answer `{provider, candidates: [...]}`, a flat list in smia's priority order. A kind SHALL NOT group candidates into keyed objects; a grouping dimension (the dialect of a transcription) SHALL be a field on the candidate, and the caller SHALL group by it if it wants to. The single exception is a provider that cannot return audio at all and answers with a link (`/tts`'s `forvo`, `filmot`), which SHALL answer `{provider, candidates: [], url}`.

#### Scenario: Dialect is a field, not a key
- **WHEN** `/ipa` answers for a word with transcriptions in three dialects
- **THEN** the response holds one flat `candidates` list whose entries carry `dialect`, and no `groups` object
