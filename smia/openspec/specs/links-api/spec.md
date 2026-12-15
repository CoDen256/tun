# links-api Specification

## Purpose

`POST /links` returns, in one answer, the places a human can open to hear or find a word (forvo, filmot). No data is fetched and no provider is chosen: each link is a pure function of the query and language. Split out of `/tts`, which now means "audio bytes exist".

## Requirements

### Requirement: /links returns every link provider at once
`POST /links {query, lang}` SHALL answer `{query, links: [{provider, url}]}`,
holding **one entry per registered link provider**, in registry order.

This is the **one kind that does not take a `provider`**, and it is a named
exception to "the caller names exactly one provider per call": `/links`
returns places for a human to look, not an answer to choose between, so
there is nothing to select. The exception SHALL NOT be extended to any kind
that returns data.

A link provider SHALL make **no network call**: its URL is a pure function
of `(query, lang)`. No audio is fetched and no `tts_audio` row is written.

#### Scenario: Both providers in one answer
- **WHEN** `POST /links {"query": "hygge", "lang": "nb"}`
- **THEN** `links` holds `{"provider": "forvo", "url": "https://forvo.com/word/hygge/#no"}` and `{"provider": "filmot", "url": "https://filmot.com/search/hygge/1?gridView=1&lang=no"}`

#### Scenario: No provider field is needed
- **WHEN** a caller posts `/links` without a `provider`
- **THEN** the request succeeds

#### Scenario: A phrase is quoted for filmot
- **WHEN** `/links` is called with `jeg er norsk`
- **THEN** the filmot URL wraps the phrase in `%22` at both ends, and a single-word query does not

### Requirement: Link providers are not /tts providers
`forvo` and `filmot` SHALL NOT be registered for `tts`. `GET /providers`
SHALL list them under `links`, and the `tts` list SHALL hold only providers
that can return audio.

`/tts` therefore means "audio bytes exist", and an empty `candidates` from it
is a real answer about a real word rather than a permanent property of the
provider.

#### Scenario: /tts refuses a link provider
- **WHEN** `POST /tts` is called with `provider: "forvo"`
- **THEN** the response is `400` naming `forvo` as an unknown `/tts` provider

#### Scenario: The catalogue separates them
- **WHEN** `GET /providers` is called
- **THEN** `links` holds `forvo` and `filmot`, and `tts` holds neither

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
