## ADDED Requirements

### Requirement: /tts accepts the part-of-speech hint and reads gender from the query
`POST /tts` SHALL accept `{query, lang, provider, pos?}`. `pos` holds one
canonical value (candidate-contract) and orders candidates without removing
any. The gender hint is the **article inside `query`** (`et fyr`); no
`gender` request field SHALL be accepted. A provider whose recordings carry
no part of speech SHALL ignore both signals.

#### Scenario: Hint is accepted and changes nothing but order
- **WHEN** `/tts` is called for a word with `pos` set, and again without it
- **THEN** both responses contain the same set of candidates, differing only in order

#### Scenario: Inert for a word-level provider
- **WHEN** `/tts` is called with `provider=kaikki` and a `pos` hint
- **THEN** the response body is identical to the same request without the hint

### Requirement: /tts resolves the query to its base form and never to a lemma
smia SHALL reduce `query` to its base form with the same parsing
`/inflections` applies — parentheses ignored, a leading `å`, `en`, `ei`,
`et` removed (the article still read as a gender hint), a trailing particle
or `seg` kept — and SHALL NOT resolve an inflected form to its lemma. The
`pygmalion` provider's own normalized and particle-stripped tiers are
unaffected.

#### Scenario: Infinitive marker and article removed
- **WHEN** `/tts` is called for `å stille` and for `stille`
- **THEN** both return the same candidates

#### Scenario: An inflected form finds nothing
- **WHEN** `/tts` is called for `husene`
- **THEN** no candidate is returned, and in particular no recording of `hus`

### Requirement: A /tts candidate's part of speech is a list, or absent
A candidate MAY carry `pos` and `gender` as **lists**, holding every value
the recording is filed under, because a recording is of a sound and not of
a sense. A hint matches when it appears in the list. A provider whose
recordings are word-level by construction SHALL omit both fields rather
than list every part of speech the word has.

#### Scenario: One recording, several parts of speech
- **WHEN** a dict.cc recording is listed by `adv`, `adj` and `noun {m}` entries of the same word
- **THEN** its candidate's `pos` contains `adverb`, `adjektiv` and `substantiv`, and its `gender` is `["en"]` — the article, never the source's `m` (D2b)

### Requirement: The caller takes the first /tts candidate
Candidates SHALL be ordered so that the first one is the one to take; no
candidate carries a `best` or `pick` field. `/tts` is exempt from the
contiguous-group obligation, because a caller stores one recording.

#### Scenario: No flag in the payload
- **WHEN** any `/tts` response is read
- **THEN** no candidate carries `best` or `pick`

### Requirement: dict.cc /tts returns only exact-headword recordings
A `dictcc_api` candidate SHALL survive only when its entry's Norwegian
phrase — stripped of every `{…}` and `[…]` group, a leading `å `, case and
surrounding whitespace — equals the base form of the query. Recordings of
sentences, phrasal verbs, collocations and compounds SHALL be dropped, and
SHALL NOT be fetched.

#### Scenario: Phrase recordings are neither returned nor downloaded
- **WHEN** audio is requested for `rett`
- **THEN** the response holds only the recording of `rett` itself, and no audio request is made for `rett og slett`, `å ha rett`, `rett vinkel` or `Kunden har alltid rett.`

#### Scenario: A particle verb matches its own entry
- **WHEN** audio is requested for `stille om`
- **THEN** the recording of `å stille om` is returned

### Requirement: dict.cc recordings are identified by recording id, not content hash
Deduplication across entries and across both Norwegian-touching language
pairs SHALL key on dict.cc's recording id. smia SHALL persist a
`recording id → sha256` mapping and reuse the stored hash for a recording
it has fetched before, because dict.cc serves more than one encoding of a
single take and the content hash is therefore not a stable identity. The
tts-api rule "Identical recordings (same resulting `sha256`) from both
pairs SHALL be deduplicated" is superseded by this one.

#### Scenario: Two encodings of one take are one candidate
- **GIVEN** a recording dict.cc serves as two byte-different, equally long files
- **WHEN** audio is requested twice with the cache bypassed
- **THEN** both responses carry the same `sha256`, and one lookup never returns two candidates for that recording

### Requirement: One dict.cc candidate per recording, naming every entry it reads for
Surviving entries SHALL be grouped by recording id into one candidate
carrying `sha256`, `source: "human"`, `voice` (the dict.cc user name),
`context` (the phrase read, dict.cc's own form verbatim with the `{…}` and
`[…]` groups removed), `pos` and `gender` as the lists of the contributing
entries' values, and `sense` as their Norwegian sense labels joined ` / `
when any is labelled. Ordering is: candidates whose `pos` contains the
hint, then whose `gender` contains the gender hint, then the highest
`vt_usage` among contributing entries, then dict.cc's order.

#### Scenario: A shared recording matches either part of speech
- **WHEN** audio is requested for `rett` with `pos=adjektiv`, and again with `pos=substantiv`
- **THEN** the same single candidate is returned both times, its `pos` listing `substantiv`, `adverb` and `adjektiv` and its `sense` holding `riktig`, `direkte` and `domstol` joined with ` / `

### Requirement: kaikki /tts deduplicates word-level recordings and carries no part of speech
The `kaikki` provider SHALL return one candidate per distinct `mp3_url`,
deduplicated across every part-of-speech row of the word **before** any
audio is fetched, and SHALL carry neither `pos` nor `gender` — kaikki
stores the same `sounds` array on every row of a word, so its recordings
are word-level. The lookup SHALL match the base form case-insensitively.
`voice` SHALL be the dialect from the sound item's `tags` when present,
else the speaker name parsed from an `LL-…` filename, else absent; a
boilerplate filename SHALL yield neither `voice` nor `context`.

#### Scenario: One recording, not one per part-of-speech row
- **GIVEN** kaikki holds `hus` as both a noun and a verb entry with the same `sounds`
- **WHEN** audio is requested for `hus`
- **THEN** exactly one candidate is returned, with no `pos` key, and the file is downloaded once

#### Scenario: Dialect becomes the voice
- **WHEN** a sound item carries `tags: ["Fredrikstad", "dialectal"]`
- **THEN** its candidate carries `voice: "Fredrikstad"`

## MODIFIED Requirements

### Requirement: Citation-form input resolves against the dict.cc audio provider
The dict.cc `/tts` provider SHALL offer **only real human recordings**, and
SHALL NEVER offer computer-generated audio.

Availability SHALL be determined from dict.cc's own recordings endpoint,
batched once per lookup, NOT by probing the audio endpoint. The audio
endpoint synthesises when no recording exists, so a successful fetch is not
evidence of a recording.

An entry SHALL yield an audio candidate **iff** it has a recording whose
language id matches the requested language. An entry with recordings only in
the pair's other language SHALL yield no candidate and SHALL NOT be fetched.

The provider SHALL ask for audio across **every** language pair that carries
the requested language, and SHALL ask for each pair with the requested
language on its correct side — a self-lookup directed at the wrong side
returns nothing and silently hides that pair's entire dataset.

Audio bytes SHALL be fetched inside the lookup (no deferred fetch), which
the exact-headword rule above makes cheap: the recordings that are fetched
are the ones the caller can use.

The request SHALL accept the optional `pos` hint, and SHALL read a gender
hint from the article inside `query`; neither SHALL filter — superseding
this requirement's former rule that `/tts` accepts no part-of-speech
parameter and that ordering by part of speech is the caller's.

#### Scenario: An entry with no recording in the requested language is skipped
- **GIVEN** a dict.cc entry whose only recording is in the pair's other language
- **WHEN** audio is requested for the queried language
- **THEN** no candidate is returned for that entry
- **AND** no audio request is made for it

#### Scenario: Computer-generated audio is never offered
- **WHEN** audio is requested for any word
- **THEN** every returned candidate corresponds to a listed human recording
- **AND** no candidate is produced by the provider's synthetic voice

#### Scenario: Both language pairs are searched
- **GIVEN** a Norwegian phrase whose only recording lives in the EN–NO pair
- **WHEN** audio is requested for Norwegian
- **THEN** that recording is returned

#### Scenario: A misaligned recordings response is refused
- **WHEN** the recordings endpoint returns a different number of tokens than ids requested
- **THEN** the lookup raises rather than pairing recordings with the wrong entries
