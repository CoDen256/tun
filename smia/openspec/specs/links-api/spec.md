# links-api Specification

## Purpose

`POST /links` returns, in one answer, the places a human can open to hear or find a word (forvo, filmot). No data is fetched and no provider is chosen: each link is a pure function of the query and language. Split out of `/tts`, which now means "audio bytes exist".

## Requirements

### Requirement: /links returns every link provider at once
`POST /links {query, lang}` SHALL answer `{query, links: [{provider, url}]}`,
holding **one entry per registered link provider that has something to
answer with**, in registry order.

This is the **one kind that does not take a `provider`**, and it is a named
exception to "the caller names exactly one provider per call": `/links`
returns places for a human to look, not an answer to choose between, so
there is nothing to select. The exception SHALL NOT be extended to any kind
that returns data.

A link provider SHALL make **no network call**: its URL is a pure function
of `(query, lang)` and of smia's own stored configuration. No audio is
fetched and no `tts_audio` row is written.

A link provider MAY be **withheld from the answer** when its configuration
leaves it with nothing to scope to — see `filmot_channels` below. A
withheld provider contributes no entry at all; it SHALL NOT contribute an
entry with a null or placeholder URL.

#### Scenario: Every configured provider in one answer
- **WHEN** `POST /links {"query": "hygge", "lang": "nb"}` with at least one filmot channel enabled
- **THEN** `links` holds an entry for `forvo`, one for `filmot` and one for `filmot_channels`

#### Scenario: No provider field is needed
- **WHEN** a caller posts `/links` without a `provider`
- **THEN** the request succeeds

#### Scenario: A phrase is quoted for filmot
- **WHEN** `/links` is called with `jeg er norsk`
- **THEN** both filmot URLs wrap the phrase in `%22` at both ends, and a single-word query does not

### Requirement: Link providers are not /tts providers
`filmot` and `filmot_channels` SHALL NOT be registered for `tts`.
`GET /providers` SHALL list them under `links`, and the `tts` list SHALL
hold only providers that can return audio.

*(`forvo` is no longer covered by this rule. `tts-afterfixes` TA13 moved it
off `/tts` because it had no accessible API; it now has one, so it is both a
`links` provider and a `/tts` provider — see `tts-api`'s "Provider set". The
rule it illustrated is unchanged: `/tts` means "audio bytes exist", and a
provider that can only ever hand back a URL does not belong there.)*

#### Scenario: /tts refuses a link-only provider
- **WHEN** `POST /tts` is called with `provider: "filmot"` or `"filmot_channels"`
- **THEN** the response is `400` naming it as an unknown `/tts` provider

#### Scenario: The catalogue lists both roles of forvo
- **WHEN** `GET /providers` is called with `FORVO_TOKEN` configured
- **THEN** `links` holds `filmot`, `filmot_channels` and `forvo`, and `tts` holds `forvo` but neither filmot provider

### Requirement: Link providers receive the bare form
`forvo` and `filmot` SHALL build their URL from the query with a leading
article (bare or slash-joined), a leading `å`, and every parenthesized group
removed, and whitespace collapsed. Filmot's multiword quoting SHALL apply to
the result.

#### Scenario: A slash-article noun
- **WHEN** `/links` is called with `{query: "en/ei utfordring", lang: "nb"}`
- **THEN** forvo's url is `https://forvo.com/word/utfordring/#no` and filmot's searches `utfordring` unquoted

#### Scenario: An infinitive with a complement
- **WHEN** `/links` is called with `{query: "å ta farvel (med noen/noe)", lang: "nb"}`
- **THEN** forvo's url is `https://forvo.com/word/ta%20farvel/#no` and filmot's query is `%22ta+farvel%22`

### Requirement: filmot_channels searches only the operator's channels
A second link provider named `filmot_channels` SHALL build the same filmot
search URL as `filmot`, with a `channelID` parameter holding the **enabled**
channel ids from the stored allowlist (`filmot-channels`), joined by `%2C`,
in the stored display order.

It is a **separate registered provider**, not a second URL on `filmot`, so
that each has its own entry, its own place in registry order, and its own
independent on/off state in a caller's provider settings.

When the allowlist holds no enabled channel, `filmot_channels` SHALL be
withheld from the `/links` answer entirely. The unfiltered `filmot` provider
SHALL always be offered.

#### Scenario: The enabled channels are in the URL
- **WHEN** `/links` is called with `straks` and three channels are enabled
- **THEN** the `filmot_channels` URL carries `channelID=` with those three ids joined by `%2C`, in the stored order, and the `filmot` URL carries no `channelID`

#### Scenario: A disabled channel is left out
- **WHEN** a channel is switched off and `/links` is called again
- **THEN** its id is absent from the `filmot_channels` URL, and the channel is still in the stored allowlist

#### Scenario: Nothing to scope to
- **WHEN** `/links` is called with every channel disabled, or with an empty allowlist
- **THEN** `links` holds no `filmot_channels` entry, and still holds `filmot` and `forvo`

### Requirement: filmot URLs hide deleted videos
Both `filmot` and `filmot_channels` SHALL include `hideDeleted=1` in the
search URL.

*(This **reverses `dictcc-parsing-fixes` D4**, which excluded the parameter
on the ground that it was incidental to a URL the operator had pasted. The
operator confirmed on 2026-12-15, with the parameter present in a second
pasted URL, that it is intentional: a deleted video is a dead result.
Recorded as an explicit correction so the earlier reasoning is not re-applied.)*

#### Scenario: Both filmot links hide deleted videos
- **WHEN** `/links` is called with `straks`
- **THEN** both the `filmot` and the `filmot_channels` URL contain `hideDeleted=1`

### Requirement: The forvo link stays a pure function of the query
The `forvo` `links` URL SHALL remain built from `(query, lang)` alone, with **no network call** and no consultation of the Forvo API, and SHALL continue to use the bare form (`Link providers receive the bare form`) — even though `forvo` is now also a `/tts` provider with live API data behind it.

*(Operator decision, 2026-12-15: the link is a door to the site, and the
accuracy belongs on `/tts`, where the data now is. Pointing the link at
whichever entry actually holds a recording was considered and declined.)*

#### Scenario: The link does not follow the recording
- **WHEN** `/links` is called with `å overraske`, which Forvo holds a recording of only under `å overraske`
- **THEN** the forvo URL is `https://forvo.com/word/overraske/#no`, built from the bare form, and no request is made to the Forvo API
