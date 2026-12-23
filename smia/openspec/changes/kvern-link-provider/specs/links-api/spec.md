## MODIFIED Requirements

### Requirement: /links returns every link provider at once
`POST /links {query, lang}` SHALL answer `{query, links: [{provider, url}]}`,
holding **one entry per registered link provider that has something to
answer with**, in registry order.

This is the **one kind that does not take a `provider`**, and it is a named
exception to "the caller names exactly one provider per call": `/links`
returns places for a human to look, not an answer to choose between, so
there is nothing to select. The exception SHALL NOT be extended to any kind
that returns data.

A link provider other than `kvern` SHALL make **no network call**: its URL is
a pure function of `(query, lang)` and of smia's own stored configuration.
`kvern` is the one named exception (see "kvern is offered only when it has
hits"), and it calls a service inside the stack, never a third party. No audio
is fetched and no `tts_audio` row is written.

A link provider MAY be **withheld from the answer** when it has nothing to
offer: its configuration leaves it with nothing to scope to (see
`filmot_channels` below), or kvern has no hits or does not answer. A
withheld provider contributes no entry at all; it SHALL NOT contribute an
entry with a null or placeholder URL.

#### Scenario: Every configured provider in one answer
- **WHEN** `POST /links {"query": "hygge", "lang": "nb"}` with at least one filmot channel enabled and kvern holding a line with `hygge`
- **THEN** `links` holds an entry for `forvo`, one for `filmot`, one for `filmot_channels` and one for `kvern`

#### Scenario: No provider field is needed
- **WHEN** a caller posts `/links` without a `provider`
- **THEN** the request succeeds

#### Scenario: A phrase is quoted for filmot
- **WHEN** `/links` is called with `jeg er norsk`
- **THEN** both filmot URLs wrap the phrase in `%22` at both ends, and a single-word query does not

### Requirement: Link providers receive the bare form
`forvo`, `filmot`, `filmot_channels` and `kvern` SHALL build their URL from the
query with a leading article (bare or slash-joined), a leading `å`, and every
parenthesized group removed, and whitespace collapsed. Filmot's multiword
quoting SHALL apply to the result for the filmot providers only: kvern SHALL
receive the phrase unquoted, so that it matches other forms of the words.

#### Scenario: A slash-article noun
- **WHEN** `/links` is called with `{query: "en/ei utfordring", lang: "nb"}`
- **THEN** forvo's url is `https://forvo.com/word/utfordring/#no` and filmot's searches `utfordring` unquoted

#### Scenario: An infinitive with a complement
- **WHEN** `/links` is called with `{query: "å ta farvel (med noen/noe)", lang: "nb"}`
- **THEN** forvo's url is `https://forvo.com/word/ta%20farvel/#no`, filmot's query is `%22ta+farvel%22`, and kvern is asked for `ta farvel` without quotes

## ADDED Requirements

### Requirement: kvern is offered only when it has hits
A link provider named `kvern` SHALL ask kvern's `GET /api/links` whether the
phrase occurs in NRK's subtitles, authenticating with the internal service
token. When kvern reports at least one matching line, the entry's `url` SHALL
be the absolute address of kvern's search page for that phrase, as kvern
returned it. When kvern reports none, the provider SHALL be withheld.

It SHALL be offered for `lang: "nb"` only; for any other language it SHALL be
withheld without calling kvern. When kvern's address is not configured, the
provider SHALL be absent from `GET /providers` and from every answer.

Its result SHALL NOT be cached, because what kvern holds changes while the
query does not.

#### Scenario: A word said on NRK
- **WHEN** `/links` is called with a word kvern has lines for
- **THEN** `links` holds a `kvern` entry whose `url` starts with the site's public address and opens kvern's search for that word

#### Scenario: A word nobody says
- **WHEN** kvern answers with a total of 0
- **THEN** `links` holds no `kvern` entry and still holds `forvo` and `filmot`, and no provider failure is recorded

#### Scenario: A word that gets its first hit later
- **WHEN** a word had no `kvern` entry, kvern then indexes a line with it, and `/links` is called again without a forced refresh
- **THEN** the answer holds a `kvern` entry

#### Scenario: Another language
- **WHEN** `/links` is called with `lang: "de"`
- **THEN** `links` holds no `kvern` entry and kvern receives no request

### Requirement: kvern never holds back the other links
smia SHALL wait at most 1 second for kvern and SHALL NOT retry. A timeout, a
connection error, an error status, an unreadable answer or an address that is
not absolute SHALL withhold the `kvern` entry, leave every other entry
unaffected, and be recorded as a failure of the `kvern` provider.

#### Scenario: kvern is stopped
- **WHEN** `/links` is called while kvern is not running
- **THEN** the response is `200` with the `forvo` and `filmot` entries and no `kvern` entry, and provider health shows the failure

#### Scenario: kvern is stuck
- **WHEN** kvern accepts the request but does not answer
- **THEN** `/links` answers without `kvern` after about 1 second
