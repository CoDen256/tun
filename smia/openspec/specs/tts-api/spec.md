## Purpose

`POST /tts` looks up or synthesizes audio for Norwegian text, following the `lookup-cache` contract. Returns one candidate per available recording/rendering, written into smia's own private content-addressed audio cache (not a canonical store — see ecosystem audio ownership rules).

## Requirements

### Requirement: Audio lookup/synthesis returns multiple candidates
`POST /tts` SHALL accept `{text, lang, provider}` (no `voice` field) and return `{provider, candidates: [{sha256, ...metadata}]}`, calling only the named provider. A provider that has more than one recording/rendering available for the input (e.g. multiple speakers) SHALL return one candidate per recording rather than picking one. Metadata fields (e.g. `gender`, `source`, `voice`) are present when the provider supplies them.

#### Scenario: Synthesized candidate alongside a recording
- **WHEN** the named provider can both locate a real recording and synthesize a voice for the same input (e.g. `dictcc_api`'s synthetic-voice candidate)
- **THEN** the system generates the synthesized audio, stores it, and returns it as its own candidate with `sha256` and available voice metadata (e.g. `voice`), tagged distinctly from any recorded candidate

#### Scenario: Recorded-speech provider with multiple speakers
- **WHEN** the named provider has multiple real recordings for the same input (e.g. `dictcc_api`)
- **THEN** the response's `candidates` array contains one entry per recording, each with its own `sha256`

#### Scenario: Recorded-speech provider with one match
- **WHEN** the named provider locates exactly one real recording (e.g. kaikki.org's `sounds[].mp3_url`)
- **THEN** the response's `candidates` array contains exactly one entry

### Requirement: Provider set
`/tts` providers are `dictcc_api` (dict.cc's mobile-app audio backend, human recordings), `kaikki` (kaikki.org `sounds[].mp3_url`, real recordings), `pygmalion` (NTNU Pygmalion/LearnNoW human recordings in several Norwegian dialects, served from a local table) and `forvo` (forvo.com's community recordings, through its JSON API) — every one of them able to return audio bytes. `filmot` SHALL NOT be a `/tts` provider; it lives in `links-api`. piper is explicitly excluded. ElevenLabs was implemented and live-tested as a synthesis provider in `add-elevenlabs-provider`, then unregistered after live testing found its free tier 402s synthesizing with any voice this adapter can reach — it is not part of the provider set.

*(`forvo` was excluded by `tts-afterfixes` TA13 on the ground that it "has no accessible API and never will" (D-T3). That ground is gone: the operator holds an API key and the API returns named speakers and downloadable audio, measured 2026-12-15. `forvo` is therefore a `/tts` provider AND stays a `links` provider — the two kinds answer different questions about it. The exclusion stands for `filmot`, which still has no API.)*

`forvo` SHALL be registered with an availability precondition on `FORVO_TOKEN`, so that it is absent from `GET /providers` and unresolvable on `/tts` when the token is not configured, rather than failing at request time.

Because dict.cc has no monolingual Norwegian dictionary, a `lang=nb` lookup against `dictcc_api` SHALL check both Norwegian-touching dict.cc pairs (NO↔DE and NO↔EN) and merge their audio candidates, rather than only the one pair a word happens to be filed under. Identical recordings from both pairs SHALL be deduplicated into a single candidate, keyed on dict.cc's recording id (see "dict.cc recordings are identified by recording id, not content hash"), which supersedes deduplication by `sha256`.

#### Scenario: No local synthesis fallback
- **WHEN** no configured provider has audio for the requested input
- **THEN** the system returns the provider's failure rather than falling back to a local synthesis engine

#### Scenario: dictcc_api returns both a recording and a synthesized candidate
- **WHEN** `provider=dictcc_api` is used for a word that dict.cc has both a human recording and a synthesized voice for
- **THEN** the response's `candidates` array contains one entry per source, each tagged with a `source` of `human` or `synthetic` (and, for synthetic candidates, the `voice` used)

#### Scenario: A Norwegian word's audio is only in one of dict.cc's two pairs
- **WHEN** `provider=dictcc_api`, `lang=nb` is used for a word that has a recording in dict.cc's NO↔EN data but not its NO↔DE data
- **THEN** the response's `candidates` still includes that recording, sourced from the NO↔EN pair

#### Scenario: Both pairs resolve to the same recording
- **WHEN** both of dict.cc's Norwegian-touching pairs list the same recording id for a word
- **THEN** the response's `candidates` includes that recording once (by recording id), not twice

#### Scenario: One pair fails, the other succeeds
- **WHEN** `provider=dictcc_api`, `lang=nb` is used and one of the two Norwegian-touching pairs' requests fails (network or parse error) while the other succeeds
- **THEN** the response still includes the successful pair's candidates, rather than the whole request failing

#### Scenario: pygmalion is a listed provider
- **WHEN** `GET /providers` is called after the pygmalion recordings have been imported
- **THEN** the `tts` kind lists `pygmalion` and reports its current recording count, per the `provider-catalog` capability

#### Scenario: Only audio providers
- **WHEN** `GET /providers` is called with `FORVO_TOKEN` configured
- **THEN** the `tts` list holds exactly `dictcc_api`, `forvo`, `kaikki`, `pygmalion`

#### Scenario: forvo without its token
- **WHEN** `GET /providers` is called with `FORVO_TOKEN` unset
- **THEN** the `tts` list does not hold `forvo`, and `POST /tts` with `provider: "forvo"` is `400`

#### Scenario: A link-only provider is not a /tts provider
- **WHEN** `POST /tts` is called with `provider: "filmot"`
- **THEN** the response is `400` naming it as an unknown `/tts` provider

### Requirement: Audio bytes served by content hash
The system SHALL expose `GET /tts/{sha256}` returning the raw audio bytes for a previously created clip, independent of the `lookup-cache` metadata-only `GET /<kind>/{id}` contract.

#### Scenario: Fetching generated audio
- **WHEN** `GET /tts/{sha256}` is called with a hash returned by a prior `POST /tts`
- **THEN** the system returns the audio bytes with an appropriate audio `Content-Type`

### Requirement: smia's audio cache is private, not canonical
Per the ecosystem's audio ownership rule, smia's `/tts` cache SHALL be treated as a private optimization, not a store of record. Callers (e.g. stabbur) that need durable audio SHALL copy bytes into their own canonical storage rather than relying on smia's cache long-term.

#### Scenario: smia cache eviction does not affect canonical storage
- **WHEN** smia evicts or loses a cached clip
- **THEN** no other service's canonical audio is affected, because canonical copies live elsewhere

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

Audio bytes of an exact headword match SHALL be fetched inside the lookup; a
superset match is listed without its audio (Requirement: A superset
candidate is listed, not downloaded), which keeps the fetches to the recordings
the caller can use.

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

#### Scenario: A later entry's recording is reachable
- **WHEN** a word's first dict.cc entry has no human recording and a later entry does
- **THEN** the later entry's recording is returned as a candidate

#### Scenario: Both language pairs are searched
- **GIVEN** a Norwegian phrase whose only recording lives in the EN–NO pair
- **WHEN** audio is requested for Norwegian
- **THEN** that recording is returned

#### Scenario: A misaligned recordings response is refused
- **WHEN** the recordings endpoint returns a different number of tokens than ids requested
- **THEN** the lookup raises rather than pairing recordings with the wrong entries

### Requirement: Pygmalion dialect recordings
`POST /tts` with `provider=pygmalion` and `lang=nb` SHALL look up the casefolded, whitespace-trimmed `text` first as an exact match against the imported Pygmalion recording table (falling back to the normalized tier of the requirement "Pygmalion falls back to normalized matching" only when the exact match finds nothing), and SHALL return one candidate per recording of that word across all dialects. Each candidate SHALL be `{sha256, source: "human", transcript, dialect, place}`, where `transcript` is the stored word the recording speaks, `dialect` one of the six canonical values (candidate-contract) via the shared mapping table, and `place` the recording town (e.g. `Oslo`, `Bergen`, `Sandnessjøen`); it carries no `voice` and no `context`. Candidates SHALL be ordered in the fixed dialect order, then by recording order within a place, and SHALL be deduplicated by `sha256`. The provider SHALL NOT apply the `norwegian-input` query-variant fan-out or any inflection. A word with no recording SHALL yield `{provider, candidates: []}`, which is a successful response and not an error. A `lang` other than `nb` SHALL yield `candidates: []`.

The audio bytes SHALL be stored in smia's private audio cache and served by `GET /tts/{sha256}`, and the provider's source data SHALL be loaded from the committed Pygmalion manifest at startup only when its table is empty.

#### Scenario: A word with recordings in several dialects
- **WHEN** `POST /tts` is called with `{text: "led", lang: "nb", provider: "pygmalion"}` and the data holds two Oslo recordings and one Bergen recording of `led`
- **THEN** the response's `candidates` contains three entries, each with `source: "human"` and a `sha256`, the two Oslo entries (`dialect: "east"`, `place: "Oslo"`) first and the Bergen entry (`dialect: "west"`, `place: "Bergen"`) after

#### Scenario: Multiple recordings in one dialect are all returned
- **WHEN** a word has two recordings in the Oslo dialect
- **THEN** both are returned as separate candidates in recording order, rather than one being picked

#### Scenario: Matching ignores case and surrounding whitespace
- **WHEN** `POST /tts` is called with `{text: "  Led ", lang: "nb", provider: "pygmalion"}`
- **THEN** the response contains the same candidates as for `led`

#### Scenario: Phrases match only as exact entries
- **WHEN** `POST /tts` is called with `{text: "la du", lang: "nb", provider: "pygmalion"}` and the data holds that exact phrase
- **THEN** the response contains that phrase's recordings, and `la deg` — which is not in the data — yields `candidates: []`

#### Scenario: Unknown word yields an empty, successful response
- **WHEN** `POST /tts` is called with a word the Pygmalion data does not contain
- **THEN** the response is `{provider: "pygmalion", candidates: []}` with no error

#### Scenario: Non-Norwegian language yields no candidates
- **WHEN** `POST /tts` is called with `provider=pygmalion` and `lang` other than `nb`
- **THEN** the response's `candidates` is empty

#### Scenario: An exact phrase wins over its bare noun
- **WHEN** `POST /tts` is called with `{text: "en kalv", lang: "nb", provider: "pygmalion"}` and the data holds the exact entry `en kalv`
- **THEN** only `en kalv`'s recordings are returned, each with `transcript: "en kalv"`, and the bare noun `kalv` is not consulted

#### Scenario: Returned audio is retrievable
- **WHEN** a `sha256` returned by `pygmalion` is requested with `GET /tts/{sha256}`
- **THEN** the system returns the recording's bytes with an `audio/mpeg` `Content-Type`

#### Scenario: Import runs only on an empty table
- **WHEN** smia starts and the Pygmalion table already contains rows
- **THEN** the import is skipped, and when the table is empty the manifest's `status: "ok"` rows are imported

#### Scenario: Import rejects a corrupted file
- **WHEN** a manifest row's file hashes to a value other than the row's recorded `sha256`
- **THEN** that row is skipped and counted, and nothing for it enters the audio cache or the table

#### Scenario: Missing manifest does not stop startup
- **WHEN** the manifest file is absent at startup
- **THEN** startup continues with a warning, and the provider returns empty candidate lists

### Requirement: Pygmalion falls back to normalized matching
The `pygmalion` provider SHALL answer from the first of these tiers that yields at least one recording, and SHALL NOT mix tiers: (1) the casefolded, trimmed input equals the stored word; (2) the normalized input equals the stored word's normalized match key. There is no third, particle-stripped tier: removing a trailing particle would offer a recording of a subset of the query, which `/tts` never does (`tts-afterfixes` TA7). Normalization SHALL casefold, collapse whitespace, drop surrounding punctuation, drop one leading `å`, `en`, `ei`, `et`, `ein` or `eit` when followed by another token, and join ` + ` compounds into one word. Every candidate SHALL carry `transcript` set to the stored word text it matched, and none carries `context`.

#### Scenario: Article-stored word found by its bare form
- **WHEN** the corpus stores `ei avis` and the request is `{text: "avis", provider: "pygmalion"}`
- **THEN** the response holds that word's recordings, each with `transcript: "ei avis"`

#### Scenario: Article in the query
- **WHEN** the corpus stores `bil` and the request text is `en bil`
- **THEN** the response holds `bil`'s recordings with `transcript: "bil"`

#### Scenario: Compound written with plus
- **WHEN** the corpus stores `bok + handel` and the request text is `bokhandel`
- **THEN** the response holds its recordings with `transcript: "bok + handel"`

#### Scenario: Exact hit is not diluted
- **WHEN** the corpus stores both `avis` and `ei avis` and the request text is `avis`
- **THEN** only the recordings of `avis` are returned, with `transcript: "avis"`

#### Scenario: A subset is never offered
- **WHEN** audio is requested for `stille opp` from pygmalion, which holds a recording of `stille` but none of `stille opp`
- **THEN** the response is `{"candidates": []}` and no candidate has `transcript: "stille"`

### Requirement: dict.cc human candidates name their speaker
A `dictcc_api` `/tts` candidate with `source: "human"` SHALL carry `voice` set to the dict.cc user name of the recording it is, taken from the recording key `<recId>_<user>_<country>_lid<N>_v`. When dict.cc can serve a specific recording, every Norwegian recording of an entry SHALL be its own candidate with its own `voice`. When it cannot, `voice` SHALL be present only if the entry has exactly one Norwegian recording, and absent otherwise.

#### Scenario: Single recording names its speaker
- **WHEN** an entry has exactly one Norwegian recording by user `X`
- **THEN** its candidate has `source: "human"` and `voice: "X"`

#### Scenario: No guessing
- **WHEN** an entry has two Norwegian recordings and dict.cc cannot serve them separately
- **THEN** the candidate carries no `voice`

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
`pygmalion` provider's own normalized tier is unaffected; its
particle-stripped tier no longer exists.

#### Scenario: Infinitive marker and article removed
- **WHEN** `/tts` is called for `å stille` and for `stille`
- **THEN** both return the same candidates

#### Scenario: An inflected form finds nothing
- **WHEN** `/tts` is called for `husene`
- **THEN** no candidate is returned, and in particular no recording of `hus`

### Requirement: A /tts candidate's part of speech is a list, or absent
A candidate MAY carry `pos` as a **list**, holding every value
the recording is filed under, because a recording is of a sound and not of
a sense. A hint matches when it appears in the list. A provider whose
recordings are word-level by construction SHALL omit it rather
than list every part of speech the word has.

#### Scenario: One recording, several parts of speech
- **WHEN** a dict.cc recording is listed by `adv`, `adj` and `noun {m}` entries of the same word
- **THEN** its candidate's `pos` contains `adverb`, `adjektiv` and `substantiv`, and the article in its `senses` is `{en}`, never the source's `m` (D2b)

### Requirement: The caller takes the first /tts candidate
Candidates SHALL be ordered so that the first one is the one to take; no
candidate carries a `best` or `pick` field. `/tts` is exempt from the
contiguous-group obligation, because a caller stores one recording.

#### Scenario: No flag in the payload
- **WHEN** any `/tts` response is read
- **THEN** no candidate carries `best` or `pick`

### Requirement: /tts offers every recording containing the query, never a subset of it
*(Replaces "dict.cc /tts returns only exact-headword recordings". DT1's
exact-only filter is reversed: it hid every expression the operator wanted
offered. The rule applies to every `/tts` provider, not just dict.cc.)*

- the query's **headword** is its text with `å` and a leading `en`/`ei`/`et`
  removed, case- and punctuation-insensitive. Particles are **not** removed:
  `stille` and `stille om` are different headwords;
- a recording whose transcript **contains** that headword SHALL be offered;
- a recording whose transcript is a **subset** of it SHALL NOT be offered,
  ever.

#### Scenario: A superset is offered
- **WHEN** audio is requested for `stille`
- **THEN** the response includes a candidate whose `transcript` is `å stille om`, alongside the exact `stille` and `å stille`

#### Scenario: A subset is never offered
- **WHEN** audio is requested for `stille opp` from pygmalion, which holds a recording of `stille` but none of `stille opp`
- **THEN** the response is `{"candidates": []}` and no candidate has `transcript: "stille"`

#### Scenario: Articles are ignored, particles are not
- **WHEN** audio is requested for `avis`, and separately for `ei avis`
- **THEN** both return the same candidates, each with `transcript: "ei avis"`
- **AND** a request for `stille om` returns no candidate whose `transcript` is `stille` or `å stille`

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
`transcript` (the phrase read, dict.cc's own form verbatim with the `{…}` and
`[…]` groups removed), `pos` as the list of the contributing entries' values,
and `senses` per Requirement: Senses are a list with one member per gender.
The candidate carries no `context`, `sense` or `gender`. Ordering is
specified by Requirement: /tts orders candidates by part of speech, then
headword, then gender.

#### Scenario: A shared recording matches either part of speech
- **WHEN** audio is requested for `rett` with `pos=adjektiv`, and again with `pos=substantiv`
- **THEN** the same single candidate is returned both times, its `pos` listing `substantiv`, `adverb` and `adjektiv` and its `senses` being `["[direkte / riktig]", "[domstol] {en}"]`

### Requirement: kaikki /tts deduplicates word-level recordings and carries no part of speech
The `kaikki` provider SHALL return one candidate per distinct `mp3_url`,
deduplicated across every part-of-speech row of the word **before** any
audio is fetched, and SHALL carry no `pos` — kaikki
stores the same `sounds` array on every row of a word, so its recordings
are word-level. The lookup SHALL match the base form case-insensitively.
`dialect` (and `place`) SHALL come from the sound item's `tags` through the shared mapping table when present; `voice` SHALL be the speaker name parsed from an `LL-…` filename, else absent; a boilerplate filename SHALL yield no `voice`. `transcript` is the base form.

#### Scenario: One recording, not one per part-of-speech row
- **GIVEN** kaikki holds `hus` as both a noun and a verb entry with the same `sounds`
- **WHEN** audio is requested for `hus`
- **THEN** exactly one candidate is returned, with no `pos` key, and the file is downloaded once

#### Scenario: Dialect comes from the tags
- **WHEN** a sound item carries `tags: ["Fredrikstad", "dialectal"]`
- **THEN** its candidate carries `dialect: "east"` and `place: "Fredrikstad"`, and no `voice`

### Requirement: A /tts candidate names what it speaks
Every candidate, from every provider, SHALL carry **`transcript`**: the text
the recording actually speaks. It SHALL be present even when it equals the
query. The field `context` SHALL NOT be emitted by `/tts`.

#### Scenario: Always present, one meaning
- **WHEN** any provider returns any candidate
- **THEN** it carries `transcript`, and no candidate carries `context`

### Requirement: Senses are a list with one member per gender
A candidate MAY carry **`senses`**, a **list** of strings with **one member
per distinct gender** among **the source entries that candidate is attached
to** — never over every entry of the word — each written
`[sense / sense / …] {article}`:

- entries are grouped by their **mapped article**, "no gender" being its own
  group. Groups keep first-appearance order;
- within a group, every distinct sense label is joined with ` / ` inside one
  `[…]`, in first-appearance order;
- the gender mark goes in `{…}` **mapped to the article vocabulary**
  (`m`→`en`, `f`→`ei`, `n`→`et`, `m/f`→`en/ei`). A payload SHALL NOT contain
  `{m}`, `{f}` or `{n}` — D2b is unchanged and no exception to it exists;
- **register labels are dropped** (`uform.`, `også fig.`): they describe how
  a word is used, not which sense it is;
- a group with **neither** sense nor gender contributes nothing, and `senses`
  SHALL be **omitted entirely** when it would be empty — never `[]`.

The singular `sense` field SHALL NOT be emitted.

#### Scenario: Entries sharing a gender merge into one member
- **WHEN** audio is requested for `fyr`, whose two recordings are each attached to masculine and neuter dict.cc entries
- **THEN** each candidate's `senses` has exactly one member ending `{en}` and one ending `{et}`, with that candidate's own masculine sense labels joined by ` / ` inside the `{en}` member
- **AND** no member contains `uform.`, `også fig.`, `{m}` or `{n}`

#### Scenario: A candidate shows only its own entries' senses
- **WHEN** two recordings of one word are attached to different subsets of its entries
- **THEN** neither candidate's `senses` contains a label from an entry it is not attached to

#### Scenario: The genderless group is its own member
- **WHEN** audio is requested for `rett`, held as `rett`, `rett [direkte]`, `rett [riktig]`, `rett {m}` and `rett {m} [domstol]`
- **THEN** `senses` is exactly `["[direkte / riktig]", "[domstol] {en}"]`

#### Scenario: Nothing to say, no field
- **WHEN** a recording's only entry carries neither a sense label nor a gender, as the bare `stille` does
- **THEN** the candidate carries no `senses` key, not an empty list

### Requirement: /tts carries no gender field
A `/tts` candidate SHALL NOT carry `gender`. It is derivable from what the
candidate already shows — the `{article}` inside `senses`, or the article
inside `transcript` — so a separate field would repeat it.

smia SHALL still derive gender internally to order candidates. This is a
named `/tts` exception to the candidate-contract's gender requirement.

#### Scenario: No gender key
- **WHEN** any `/tts` candidate is returned
- **THEN** it carries no `gender` key and no singular `sense` key

#### Scenario: Gender remains readable
- **WHEN** dict.cc returns a recording attached to both neuter and masculine entries of `fyr`
- **THEN** `{et}` and `{en}` both appear in that candidate's `senses`, so the neuter reading is visible without a `gender` field

### Requirement: A recording that belongs to a dialect says so
A candidate whose source attributes it to a Norwegian dialect SHALL carry
`dialect` — one of `standard, east, southwest, west, central, north` — and
MAY carry `place`, the recording town, using the **same vocabulary and
mapping table** `/ipa` uses. No second copy of that table exists.

`voice` SHALL mean the **speaker** and SHALL be absent when the provider has
no speaker name. A provider with no dialect information SHALL carry neither
`dialect` nor `place` rather than inventing one.

Candidates SHALL be returned in the fixed dialect order, and **every**
recording SHALL be returned — several takes of one word in one place are each
their own candidate.

#### Scenario: Pygmalion recordings carry their dialect
- **WHEN** audio is requested for `vann` from pygmalion
- **THEN** the Oslo recording carries `dialect: "east"`, `place: "Oslo"`, and no `voice`
- **AND** Bergen carries `west`, Stavanger `southwest`, Trondheim and Malm `central`, Tromsø and Sandnessjøen `north`

#### Scenario: Every take is kept, in dialect order
- **WHEN** audio is requested for `led` from pygmalion, which holds two takes in each of eight places
- **THEN** sixteen candidates are returned, their `dialect` values in the order `east, southwest, west, central, north`

### Requirement: A speaker's dialect is assigned by the operator
smia SHALL store a mapping from **`(provider, speaker)`** to one canonical
dialect, and `/tts` SHALL emit `dialect` for a candidate whose speaker is
assigned. An **unassigned** speaker SHALL carry no `dialect` key — never a
guessed one.

The operator SHALL be able to see every speaker smia has observed, assigned
or not, and to assign one, with the change taking effect on the next request
and without a restart.

#### Scenario: Unassigned speaker, no dialect
- **WHEN** dict.cc returns a recording by `mtbboy1993` and no assignment exists
- **THEN** the candidate carries `voice: "mtbboy1993"` and no `dialect`

#### Scenario: Assignment takes effect immediately
- **WHEN** the operator assigns `mtbboy1993` the dialect `east`
- **THEN** the next `/tts` response for that recording carries `dialect: "east"`, with no restart

#### Scenario: The key includes the provider
- **WHEN** two providers each name a speaker `x`
- **THEN** assigning one does not assign the other

### Requirement: A superset candidate is listed, not downloaded
An **exact** headword match SHALL be returned with its audio fetched and its
`sha256` present. A **superset** match SHALL be returned as metadata only:
`transcript` and `senses` present, `audio: true`, **no `sha256`**, and no
audio downloaded for it.

The caller obtains a superset's audio by calling `POST /tts` again with that
exact transcript, which returns it as an exact match with `sha256`.

#### Scenario: Supersets cost no downloads
- **WHEN** audio is requested for `rett`, which dict.cc holds alongside `rett og slett`, `å ha rett`, `rett vinkel` and `Kunden har alltid rett.`
- **THEN** only the recording of `rett` itself is downloaded
- **AND** the others appear as candidates carrying `audio: true` and no `sha256`

#### Scenario: Fetching a listed superset
- **WHEN** `POST /tts` is called with the transcript `å stille om`
- **THEN** one candidate is returned with `sha256`, and `GET /tts/{sha256}` serves the audio bytes

### Requirement: /tts orders candidates by part of speech, then headword, then gender
`/tts` SHALL order its candidates after the cache read, by these keys, major
first:

1. `pos` contains the request's hint;
2. the candidate's transcript headword equals the query's headword;
3. the derived gender matches the gender read from the query's article.

Within one bucket the provider's own order is kept, and the dialect order
applies. Ordering SHALL NOT withhold any candidate.

When no explicit `pos` is given, the request SHALL read the **text's own**
part-of-speech signal, exactly as `/inflections` and `/ipa` do — `å stille`
asserts *verb*.

#### Scenario: The exact headword outranks a superset
- **WHEN** audio is requested for `stille` with `pos: "verb"`
- **THEN** the first candidate's `transcript` is `å stille`, and one whose `transcript` is `å stille om` sorts after it

#### Scenario: The text's own signal is read
- **WHEN** audio is requested for `å stille` with no `pos` field
- **THEN** the first candidate's `pos` contains `verb`

#### Scenario: The hint changes order only
- **WHEN** audio is requested for `stille` with `pos: "verb"`, and again with `pos: "adjektiv"`
- **THEN** the same candidates are returned both times, in a different order

### Requirement: /tts rejects a lemma field
`POST /tts` SHALL answer `400` when the body carries `lemma`, naming it as an
unknown field — the same treatment `/ipa` gives it.

#### Scenario: lemma is refused
- **WHEN** a caller posts `{"query": "bil", "lemma": "bil", "lang": "nb"}`
- **THEN** the response is `400` naming `lemma` as an unknown field

### Requirement: dict.cc <…> marks are annotation groups
For `provider=dictcc_api` and `provider=dictcc_static`, a `<…>` group in a dict.cc term (an abbreviation or symbol mark, `gull <Au>`) SHALL be an annotation group exactly like `{…}` and `[…]`: removed before any headword comparison and from every emitted text. `transcript` SHALL omit it, and its content SHALL appear among the candidate's `senses` brackets like the other labels.

#### Scenario: Two speakers, two recordings
- **WHEN** `dictcc_api` is asked for `et gull`
- **THEN** two candidates with `transcript` `gull`, voices `DasNi23` and `mtbboy1993`, each carry a `sha256`, and the two `sha256` values differ

### Requirement: forvo resolves a query through a substring search, not a single word lookup
A `forvo` lookup SHALL discover entries with Forvo's `words-search` action — a substring search over the language's entries — and SHALL NOT answer from a single-form `word-pronunciations` call.

Forvo's index is **literal**: `overraske` and `å overraske` are different
entries, and either may be the one that holds a recording.

An entry reported with **no pronunciations** SHALL NOT become a candidate.

`words-search` returns at most one (standard) pronunciation per entry. For
every entry that becomes a candidate source, the adapter SHALL fetch that
entry's **full** recording list through `word-pronunciations`, so an entry
with several recordings contributes all of them.

#### Scenario: The bare form has nothing and the infinitive does
- **WHEN** `POST /tts {"query": "overraske", "lang": "nb", "provider": "forvo"}` is called, and Forvo holds 0 recordings for `overraske` and 1 for `å overraske`
- **THEN** `candidates` holds the `å overraske` recording, and the response is not empty

#### Scenario: Every recording of an entry is offered
- **WHEN** audio is requested for `hygge`, which Forvo holds four Norwegian recordings of
- **THEN** `candidates` holds one entry per Norwegian recording, not only the standard one

#### Scenario: An entry with no recording is dropped
- **WHEN** audio is requested for `vilje`, whose search result includes `vilje`, `en vilje` and `med vitende og vilje`, all with zero pronunciations
- **THEN** none of those three appears in `candidates`

### Requirement: forvo obeys the existing containment and superset rules
A `forvo` candidate set SHALL follow "/tts offers every recording containing
the query, never a subset of it" and "A superset candidate is listed, not
downloaded" **unchanged** — no vocabulary and no rule is added for this
provider.

In particular, because the headword is the query with a leading `å` and a
leading `en`/`ei`/`et` removed, an entry differing from the query only by
those tokens is an **exact** match, downloaded with its `sha256`; an entry
containing the headword plus further words is a **superset**, returned with
`audio: true` and no `sha256`.

#### Scenario: The article does not split the answer
- **WHEN** audio is requested for `et hus`, and Forvo holds separate recordings of `hus` (Angelhead) and `et hus` (mabo3)
- **THEN** both are exact candidates carrying `sha256`, and the same two are returned for the query `hus`

#### Scenario: A longer entry is listed, not downloaded
- **WHEN** audio is requested for `hus`, and Forvo holds `et lite hus`, `okkupert hus` and `Representantenes hus`
- **THEN** each appears as a candidate with `audio: true` and no `sha256`, and no audio is fetched for it

#### Scenario: A superset carries the word when the word has nothing
- **WHEN** audio is requested for `vilje`, which Forvo holds no recording of, while `med vilje` has one
- **THEN** `candidates` holds `med vilje` with `audio: true` and no `sha256`

#### Scenario: Fetching a listed forvo superset
- **WHEN** `POST /tts` is called with `query: "med vilje"` and `provider: "forvo"`
- **THEN** one candidate is returned with `sha256`, and `GET /tts/{sha256}` serves the audio bytes

### Requirement: A forvo candidate names its speaker and speaks its entry
A `forvo` candidate SHALL carry `voice` set to the contributor's Forvo
username, `transcript` set to the **entry's own text** (not the query), and
`source: "human"`. Forvo publishes no synthetic recordings, so no `forvo`
candidate carries `source: "synthetic"`.

Within the provider, candidates SHALL be ordered by Forvo's own quality
signals — rating, then positive votes, then hit count — before the
cross-provider ordering `/tts` already applies.

#### Scenario: The speaker is named
- **WHEN** audio is requested for `utfordring`, recorded by the Forvo user `Kadmium`
- **THEN** the candidate carries `voice: "Kadmium"`, `transcript: "utfordring"` and `source: "human"`

#### Scenario: The transcript is the entry, not the query
- **WHEN** audio is requested for `overraske` and the recording found is of `å overraske`
- **THEN** that candidate's `transcript` is `å overraske`

### Requirement: Only Norwegian contributors are offered for Norwegian
A `forvo` candidate whose contributor's country is not Norway SHALL NOT be returned for a `lang=nb` lookup. Forvo reports a contributor's **country** and nothing finer.

#### Scenario: A foreign contributor is excluded
- **WHEN** audio is requested for `hygge`, whose Forvo recordings include one by `MartinSalthe` (country Germany)
- **THEN** that recording is not among the candidates, and the Norwegian-country recordings are

### Requirement: A forvo speaker's dialect is assigned by the operator
Forvo exposes no city and no region for a contributor, so a dialect SHALL
NOT be derived from its data. A `forvo` speaker SHALL be assignable through
the **existing** `speaker_dialect` mapping and `/speakers` endpoints, under
the provider name `forvo`, exactly as `dictcc_api` speakers already are. An
unassigned forvo speaker's candidates carry no `dialect` key, never a
guessed one.

#### Scenario: A forvo speaker appears for assignment
- **WHEN** a `/tts` lookup has returned a candidate with `voice: "Kadmium"` from `forvo`, and `GET /speakers` is called
- **THEN** the list holds `{provider: "forvo", speaker: "Kadmium", dialect: null}`

#### Scenario: An assigned dialect reaches the next lookup
- **WHEN** the operator assigns `east` to the forvo speaker `astarkvedja` and the same `/tts` lookup is repeated
- **THEN** that candidate carries `dialect: "east"`, and the recording is not fetched again
