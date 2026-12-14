# Spec Delta — candidate-contract

## MODIFIED Requirements

### Requirement: Part of speech is a structured canonical list
A candidate SHALL carry `pos` as a **list** of the canonical values `substantiv`, `verb`, `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`, `subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk` — one vocabulary, identical in smia and stabbur, for every kind and every provider. A list is used even when it holds one value, so a caller has one code path; `pos` SHALL be omitted entirely when the provider attributes no part of speech, never emitted as an empty list. A provider's own vocabulary SHALL be mapped inside smia and SHALL NOT leak. No candidate SHALL encode part of speech only inside another string field.

**Exception — `/inflections`:** an `/inflections` candidate is by definition one lemma × part of speech × gender class, so its `pos` SHALL be a single canonical value (a string), never a list (operator, 2026-12-07, `inflections-afterfixes` AF2). The vocabulary is the same.

**A provider's compound tag SHALL be read down to its head.** When a provider's own part-of-speech value packs a subcategory into one string (nst writes `PM|person|SUR`, `PM|place|GEO`, `PM|group|COM`, `PM||UNS`), the mapping SHALL use the leading field and discard the subcategory, rather than failing to match the whole string and silently omitting `pos` (operator, 2026-12-08, `ipa-afterfixes` PA7).

**An assembled `/ipa` phrase SHALL carry the head's part of speech.** A candidate smia assembled from several words SHALL carry `pos` equal to the **head word's** `pos` list, narrowed to the request's hint when one was given; the particle and the complement contribute nothing. It SHALL NOT be omitted merely because the candidate was assembled (operator, 2026-12-08, `ipa-afterfixes` PA4).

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

#### Scenario: A compound provider tag
- **WHEN** nst marks a row `PM|person|SUR`, `PM|place|GEO`, `PM|group|COM` or `PM||UNS`
- **THEN** the candidate carries `pos: ["egennavn"]`, and the subcategory is discarded

#### Scenario: A provider's own blank value
- **WHEN** nst's row for `stillet` has an empty part-of-speech column
- **THEN** that candidate omits `pos` entirely, and does not carry `pos: []`

#### Scenario: An assembled phrase carries a part of speech
- **WHEN** `/ipa` assembles `ta opp` with the hint `pos: "verb"`
- **THEN** every assembled candidate carries `pos: ["verb"]`
