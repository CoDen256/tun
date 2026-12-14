# candidate-contract Specification

## Purpose

The conventions every smia lookup kind shares: one request vocabulary, part of speech carried as structured data, an optional part-of-speech hint that only orders, and smia ordering candidates so the first one is the one to take — so callers never parse, map or guess.

## Requirements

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

**Exception — `/inflections`:** an `/inflections` candidate is by definition one lemma × part of speech × gender class, so its `pos` SHALL be a single canonical value (a string), never a list (operator, 2026-12-07, `inflections-afterfixes` AF2). The vocabulary is the same.

**A provider's compound tag SHALL be read down to its head.** When a provider's own part-of-speech value packs a subcategory into one string (nst writes `PM|person|SUR`, `PM|place|GEO`, `PM|group|COM`, `PM||UNS`), the mapping SHALL use the leading field and discard the subcategory, rather than failing to match the whole string and silently omitting `pos` (operator, 2026-12-08, `ipa-afterfixes` PA7).

**An assembled `/ipa` phrase SHALL carry the head's part of speech.** A candidate smia assembled from several words SHALL carry `pos` equal to the **head word's** `pos` list, narrowed to the request's hint when one was given; the particle and the complement contribute nothing. It SHALL NOT be omitted merely because the candidate was assembled (operator, 2026-12-08, `ipa-afterfixes` PA4).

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

#### Scenario: A compound provider tag
- **WHEN** nst marks a row `PM|person|SUR`, `PM|place|GEO`, `PM|group|COM` or `PM||UNS`
- **THEN** the candidate carries `pos: ["egennavn"]`, and the subcategory is discarded

#### Scenario: A provider's own blank value
- **WHEN** nst's row for `stillet` has an empty part-of-speech column
- **THEN** that candidate omits `pos` entirely, and does not carry `pos: []`

#### Scenario: An assembled phrase carries a part of speech
- **WHEN** `/ipa` assembles `ta opp` with the hint `pos: "verb"`
- **THEN** every assembled candidate carries `pos: ["verb"]`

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

**Exception — `/definitions`:** a `/definitions` candidate is one `(entry, pos, gender)` group, so its `gender` SHALL be a single article string (`en`, `ei`, `et` or `en/ei`) on a noun whose gender the provider supplies, never a list (operator, 2026-12-09, `senses-and-expressions` SE2; this supersedes `definitions-split` DF3's rule that it carries none). A source mark SHALL be mapped to the article vocabulary.

The `m`/`f`/`n` prohibition is **unchanged and unqualified**: the `senses` strings of `/tts` and the `gender` of `/definitions` carry `en`/`ei`/`et`/`en/ei`, never a source's own marks.

#### Scenario: One gender vocabulary
- **WHEN** any candidate reports a gender
- **THEN** it is a list, and every element is one of `en`, `ei`, `et`, `en/ei`

#### Scenario: Disagreeing entries are elements, not a joined string
- **WHEN** one recording is filed under both a masculine and a neuter entry of the same word
- **THEN** its `gender` is `["en", "et"]`, and no field holds the string `en / et`

#### Scenario: Inflections and tts carry none
- **WHEN** `/inflections` or `/tts` returns a noun candidate
- **THEN** it has no `gender` key

#### Scenario: Inflections has no gender key
- **WHEN** `/inflections` returns a noun candidate
- **THEN** it has no `gender` key, and its `paradigm.article` holds the article

#### Scenario: A source gender mark never reaches a payload
- **WHEN** dict.cc marks an entry `{m}` or `{n}`
- **THEN** every place it surfaces — including a `/tts` `senses` string and a `/definitions` `gender` — spells it as an article (`{en}`, `et`), never `m` or `n`

#### Scenario: Shown with the part of speech
- **WHEN** a caller renders a noun candidate's part-of-speech badge
- **THEN** the article appears in the badge beside `substantiv`'s abbreviation

### Requirement: An optional pos hint orders candidates and never filters them
Every kind except `/translations` (which returns exactly one candidate and rejects the field) SHALL accept an optional `pos` request field holding one canonical value. When present, candidates whose `pos` list contains it SHALL be ordered ahead of others according to the kind's ranking rules. The set of candidates returned SHALL be identical with and without the hint; only their order may differ.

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

**On `/definitions`:** an item's `definition` is an object keyed by language, and each value joins same-sense alternatives with `/` (`senses-and-expressions` SE2 and its item-merge rule); google's synonym groups join with ` / `. This supersedes `definitions-split` DF4's one-equivalent-per-candidate rule.

#### Scenario: Senses of one recording
- **WHEN** one `/tts` recording serves three labelled senses
- **THEN** its `senses` members join their labels with ` / `

#### Scenario: Several explanations of one definition
- **WHEN** an `/examples` candidate's definition has several explanations
- **THEN** its `sense` joins them with `; `

#### Scenario: Definitions merge same-sense values
- **WHEN** `/definitions` merges two items that share a definition value
- **THEN** the merged item's value for that language joins them with `/`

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

### Requirement: Dialect is one vocabulary across every kind
A candidate that attributes its answer to a Norwegian dialect SHALL report it
as `dialect`, one of `standard`, `east`, `southwest`, `west`, `central`,
`north` — the same six values, from the same mapping table, on every kind
that has dialect data (`/ipa`, `/tts`). A recording town is a separate
`place` field and SHALL NOT be used as a dialect value.

A kind SHALL NOT carry a dialect inside another field: a speaker field means
the **speaker**, not the region. A provider with no dialect information SHALL
omit both fields rather than inventing a value.

#### Scenario: One table, two kinds
- **WHEN** `/ipa` and `/tts` both report a candidate recorded in Bergen
- **THEN** both carry `dialect: "west"` and `place: "Bergen"`

#### Scenario: A speaker field holds a speaker
- **WHEN** dict.cc names the speaker `mtbboy1993` and no dialect is assigned to them
- **THEN** that is the candidate's `voice`, and the candidate carries no `dialect`

### Requirement: A candidate may describe audio it has not fetched
A kind that returns audio MAY return a candidate whose audio has **not** been
downloaded. Such a candidate SHALL carry `audio: true` and SHALL NOT carry
`sha256`; a candidate whose audio has been fetched SHALL carry `sha256`. A
caller distinguishes the two by the presence of `sha256`, never by guessing.

This keeps a provider's full offering visible without paying to download all
of it, and is the shape `/examples` already uses for dict.cc recordings.

#### Scenario: Two shapes, told apart by sha256
- **WHEN** `/tts` returns an exact match and a superset match in one response
- **THEN** the exact one carries `sha256` and no `audio` key, and the superset carries `audio: true` and no `sha256`
