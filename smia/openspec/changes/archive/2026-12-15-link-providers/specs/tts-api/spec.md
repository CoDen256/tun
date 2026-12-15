## MODIFIED Requirements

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

## ADDED Requirements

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
