# Spec Delta — candidate-contract

These deltas build on `inflections-afterfixes`' and `tts-afterfixes`' versions
of the same requirements (both unarchived); the exceptions they added are
restated unchanged and a `/definitions` exception is added beside them.

## MODIFIED Requirements

### Requirement: Part of speech is a structured canonical list
A candidate SHALL carry `pos` as a **list** of the canonical values `substantiv`, `verb`, `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk` — one vocabulary, identical in smia and stabbur, for every kind and every provider. A list is used even when it holds one value, so a caller has one code path; `pos` SHALL be omitted entirely when the provider attributes no part of speech, never emitted as an empty list. A provider's own vocabulary SHALL be mapped inside smia and SHALL NOT leak. No candidate SHALL encode part of speech only inside another string field.

**Exception — `/inflections`:** an `/inflections` candidate is by definition one lemma × part of speech × gender class, so its `pos` SHALL be a single canonical value (a string), never a list (operator, 2026-12-07, `inflections-afterfixes` AF2). The vocabulary is the same.

**Exception — `/definitions`:** a `/definitions` candidate is one part-of-speech reading of one target word, so its `pos` SHALL be a single canonical value (a string) too. Its providers supply exactly one class per candidate: dict.cc's `adj adv` rows already contribute to two separate candidates, and lexin and google each label one class per group (operator, 2026-12-08, `definitions-split` DF3). The vocabulary is the same.

**Exception — `/translations`:** `/translations` SHALL NOT accept a `pos` request field and its candidates SHALL carry no `pos`, because it returns exactly one unlabelled machine rendering (`definitions-split` DF10).

#### Scenario: Source tag mapped into a list
- **WHEN** a provider's source marks an entry `noun`
- **THEN** the candidate carries `pos: ["substantiv"]`

#### Scenario: One answer serving several parts of speech
- **WHEN** `/ipa` merges one transcription that serves a verb and a noun, or `/tts` returns one recording listed by adverb, adjective and noun entries
- **THEN** that candidate's `pos` holds every one of those values

#### Scenario: A part of speech outside the vocabulary
- **WHEN** a provider's source marks an entry with a class the vocabulary has no value for
- **THEN** the candidate omits `pos`, rather than carrying the provider's own string

#### Scenario: Inflections carries a scalar
- **WHEN** `/inflections` returns a verb candidate
- **THEN** its `pos` is the string `"verb"`, not `["verb"]`

#### Scenario: Definitions carries a scalar
- **WHEN** `/definitions` returns a noun candidate
- **THEN** its `pos` is the string `"substantiv"`, not `["substantiv"]`

#### Scenario: Translations carries none
- **WHEN** `/translations` returns its candidate
- **THEN** it has no `pos` key, and a request carrying a `pos` field is rejected with a 400

### Requirement: Gender is display-only, spelled as an article
A candidate describing a Norwegian noun MAY carry `gender` as a **list of articles**, each element one of `en`, `ei`, `et`, or `en/ei` when a single entry takes either — the same list shape `pos` uses, for the same reason (one answer can serve several entries, and a caller must not branch on the shape). A single-gender candidate carries a one-element list; a candidate whose contributing entries disagree carries one element each. It is display-only: callers show it, joining with ` / ` for display, and SHALL NOT group, filter or re-order on it. smia MAY order on gender internally. No kind SHALL report gender as `m`/`f`/`n`, and no kind SHALL report it as a pre-joined string.

**Exception — `/inflections`:** an `/inflections` candidate SHALL NOT carry `gender`; a noun's gender is its `paradigm.article` (and the article in its `headword`), its one carrier (operator, 2026-12-07, `inflections-afterfixes` AF3).

**Exception — `/tts`:** a `/tts` candidate SHALL NOT carry `gender` either. It is derivable from what the candidate already shows — the `{article}` inside `senses`, or the article inside `transcript` — so a separate field would repeat it (operator, 2026-12-08, `tts-afterfixes` TA6). smia still derives it internally to order candidates.

**Exception — `/definitions`:** a `/definitions` candidate SHALL NOT carry `gender` either, for the same reason: it is the `{article}` inside a `senses` member (operator, 2026-12-08, `definitions-split` DF3). smia still derives it internally to order candidates.

The `m`/`f`/`n` prohibition is **unchanged and unqualified**: the `senses` strings of `/tts` and `/definitions` carry `{en}`/`{ei}`/`{et}`/`{en/ei}`, never a source's own marks.

#### Scenario: One gender vocabulary
- **WHEN** any candidate reports a gender
- **THEN** it is a list, and every element is one of `en`, `ei`, `et`, `en/ei`

#### Scenario: Disagreeing entries are elements, not a joined string
- **WHEN** one recording is filed under both a masculine and a neuter entry of the same word
- **THEN** its `gender` is `["en", "et"]`, and no field holds the string `en / et`

#### Scenario: Inflections, tts and definitions carry none
- **WHEN** `/inflections`, `/tts` or `/definitions` returns a noun candidate
- **THEN** it has no `gender` key

#### Scenario: A source gender mark never reaches a payload
- **WHEN** dict.cc marks an entry `{m}` or `{n}`
- **THEN** every place it surfaces — including a `/tts` or `/definitions` `senses` string — spells it `{en}` or `{et}`

### Requirement: Alternatives join with a slash, explanations with a semicolon
Where a candidate field holds several values of the same kind — spelling variants, same-sense translations, the senses one answer serves — they SHALL be joined with ` / `. Where it holds separate explanations or definitions, they SHALL be joined with `; `. No kind SHALL invent a third separator.

**On `/definitions`:** `definition` SHALL hold **one** equivalent and SHALL NOT join alternatives at all — each equivalent is its own candidate (`definitions-split` DF4). The ` / ` separator is used inside a `senses` bracket (joining labels) and, on google's `nb→nb` pair, inside a synonym group's `definition`, which is one group of same-sense words rather than a list of alternatives.

#### Scenario: Senses of one recording
- **WHEN** one `/tts` recording serves three labelled senses
- **THEN** its `senses` members join their labels with ` / `

#### Scenario: Several explanations of one definition
- **WHEN** an `/examples` candidate's definition has several explanations
- **THEN** its `sense` joins them with `; `

#### Scenario: Definitions do not join alternatives
- **WHEN** `/definitions` returns a word with two equivalents of one part of speech
- **THEN** there are two candidates, and neither `definition` contains ` / `

### Requirement: Every kind answers with a flat candidate list
A lookup SHALL answer `{provider, candidates: [...]}`, a flat list in smia's priority order. A kind SHALL NOT group candidates into keyed objects; a grouping dimension (the dialect of a transcription) SHALL be a field on the candidate, and the caller SHALL group by it if it wants to.

A kind MAY carry additional **top-level** fields describing the lookup as a whole rather than any one candidate — `/inflections`' `detected`, `/definitions`' `headword` — and these SHALL be present even when `candidates` is empty.

The former exception for a provider that answers with a link instead of audio (`{provider, candidates: [], url}`) is **removed**: `tts-afterfixes` TA13 moved `forvo` and `filmot` off `/tts` onto `/links`, which has its own `{query, links: […]}` shape and no `candidates` at all. No kind answers `candidates: []` with a `url` beside it any more.

#### Scenario: Dialect is a field, not a key
- **WHEN** `/ipa` returns transcriptions from several dialects
- **THEN** `candidates` is one flat list and each member carries `dialect`

#### Scenario: Lookup-level metadata survives an empty result
- **WHEN** `/definitions` finds no entry for a word
- **THEN** the response still carries `headword`, alongside `candidates: []`
