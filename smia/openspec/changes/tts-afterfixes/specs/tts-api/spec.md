# Spec Delta — tts-api

Amends `provider-contract-unify`'s `/tts` requirements after the operator
review of 2026-12-08. Where this delta differs, it wins — notably over
**DT1**, which it reverses.

## MODIFIED Requirements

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

### Requirement: Provider set
*(Modified: `forvo` and `filmot` move to `links-api`.)*

`/tts` providers are `dictcc_api`, `kaikki` and `pygmalion` — every one of
them able to return audio bytes. `forvo` and `filmot` SHALL NOT be `/tts`
providers.

#### Scenario: Only audio providers
- **WHEN** `GET /providers` is called
- **THEN** the `tts` list holds exactly `dictcc_api`, `kaikki`, `pygmalion`

## ADDED Requirements

### Requirement: A /tts candidate names what it speaks
Every candidate, from every provider, SHALL carry **`transcript`**: the text
the recording actually speaks. It SHALL be present even when it equals the
query. The field `context` SHALL NOT be emitted by `/tts`.

#### Scenario: Always present, one meaning
- **WHEN** any provider returns any candidate
- **THEN** it carries `transcript`, and no candidate carries `context`

### Requirement: Senses are a list in the provider's own notation
A candidate MAY carry **`senses`**, a **list** of strings, one per source
entry the recording is attached to, each written `[sense] {article}`:

- the sense label goes in `[…]`; an entry with no sense label contributes no
  bracket;
- the gender mark goes in `{…}` **mapped to the article vocabulary**
  (`m`→`en`, `f`→`ei`, `n`→`et`, `m/f`→`en/ei`). A payload SHALL NOT contain
  `{m}`, `{f}` or `{n}` — D2b is unchanged and no exception to it exists;
- **register labels are dropped** (`uform.`, `også fig.`): they describe how
  a word is used, not which sense it is;
- an entry with neither sense nor gender contributes an empty string;
- **identical members collapse** to one.

The singular `sense` field SHALL NOT be emitted.

#### Scenario: One list per word, genders in the article vocabulary
- **WHEN** audio is requested for `fyr`, which dict.cc holds as `fyr {m} [uform.] [mann]`, `fyr {m} [brann] [også fig.]`, `fyr {n}`, `fyr {m} [uform.] [ung mann]` and `fyr {m} [fyrtøy]`
- **THEN** `senses` holds `[mann] {en}`, `[brann] {en}`, `{et}`, `[ung mann] {en}` and `[fyrtøy] {en}`
- **AND** no member contains `uform.`, `også fig.`, `{m}` or `{n}`

#### Scenario: Identical entries collapse
- **WHEN** two source entries yield the same `[sense] {article}` string
- **THEN** it appears once in `senses`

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
- **WHEN** dict.cc returns the neuter and masculine entries of `fyr`
- **THEN** `{et}` and `{en}` both appear in `senses`, distinguishing them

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
