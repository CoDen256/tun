# Spec Delta — candidate-contract

## MODIFIED Requirements

### Requirement: Part of speech is a structured canonical list
A candidate SHALL carry `pos` as a **list** of the canonical values `substantiv`, `verb`, `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk` — one vocabulary, identical in smia and stabbur, for every kind and every provider. A list is used even when it holds one value, so a caller has one code path; `pos` SHALL be omitted entirely when the provider attributes no part of speech, never emitted as an empty list. A provider's own vocabulary SHALL be mapped inside smia and SHALL NOT leak. No candidate SHALL encode part of speech only inside another string field.

**Exception — `/inflections`:** an `/inflections` candidate is by definition one lemma × part of speech × gender class, so its `pos` SHALL be a single canonical value (a string), never a list (operator, 2026-12-07, `inflections-afterfixes` AF2). The vocabulary is the same.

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

### Requirement: Gender is display-only, spelled as an article
A candidate describing a Norwegian noun MAY carry `gender` as a **list of articles**, each element one of `en`, `ei`, `et`, or `en/ei` when a single entry takes either — the same list shape `pos` uses, for the same reason (one answer can serve several entries, and a caller must not branch on the shape). A single-gender candidate carries a one-element list; a candidate whose contributing entries disagree carries one element each. It is display-only: callers show it, joining with ` / ` for display, and SHALL NOT group, filter or re-order on it. smia MAY order on gender internally. No kind SHALL report gender as `m`/`f`/`n`, and no kind SHALL report it as a pre-joined string.

**Exception — `/inflections`:** an `/inflections` candidate SHALL NOT carry `gender`; a noun's gender is its `paradigm.article` (and the article in its `headword`), its one carrier (operator, 2026-12-07, `inflections-afterfixes` AF3).

#### Scenario: One gender vocabulary
- **WHEN** any candidate reports a gender
- **THEN** it is a list, and every element is one of `en`, `ei`, `et`, `en/ei`

#### Scenario: Disagreeing entries are elements, not a joined string
- **WHEN** one recording is filed under both a masculine and a neuter entry of the same word
- **THEN** its `gender` is `["en", "et"]`, and no field holds the string `en / et`

#### Scenario: Shown with the part of speech
- **WHEN** a caller renders a noun candidate's part-of-speech badge
- **THEN** the article appears in the badge beside `substantiv`'s abbreviation

#### Scenario: Inflections has no gender key
- **WHEN** `/inflections` returns a noun candidate
- **THEN** it has no `gender` key, and its `paradigm.article` holds the article
