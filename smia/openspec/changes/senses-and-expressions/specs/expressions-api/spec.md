# Spec Delta — expressions-api

## Purpose

`POST /expressions` returns the fixed expressions and idioms a dictionary prints under the queried word. Each comes with its meanings (definitions keyed by language, plus examples), as a source of new notes rather than a part of the queried word's own note.

## ADDED Requirements

### Requirement: Expression lookup is its own kind
The system SHALL expose `POST /expressions` accepting `{query, lang?, provider, pos?}` and returning `{provider, headword, candidates: [{expression, pos?, meanings: [{definitions?, examples?}]}]}`, plus `GET /expressions/{id}` returning the same payload. It SHALL be registered as a kind and SHALL use the shared lookup cache keyed on `(kind, provider, sha256(input))`. The caller SHALL name exactly one provider.

`lang` SHALL default to `nb`, and SHALL be rejected with a client error for any other value. `headword` SHALL be computed exactly as `/definitions` computes it, and SHALL be present on every response, including an empty one. A word the provider prints no expressions for SHALL return `{provider, headword, candidates: []}` with HTTP 200, cached as a valid negative result.

There SHALL be no `limit`: a provider returns every expression it prints for the word.

The response SHALL carry its keys in the order `provider`, `headword`, `candidates`, and a candidate in the order `expression`, `pos`, `meanings`, re-imposed on a cold call, a cached replay and `GET /expressions/{id}` alike.

#### Scenario: An expression lookup
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** the response is 200 with top-level keys `provider`, `headword`, `candidates` in that order, `headword` is `ta`, and `GET` on the returned `Location` gives the same body

#### Scenario: Unknown provider is named
- **WHEN** `POST /expressions` is called with `provider: "bing"`
- **THEN** the response is a 400 naming `bing` as not an `expressions` provider and listing the available ones

#### Scenario: Nothing printed
- **WHEN** `POST /expressions {query:"zzzqqq", provider:"ordbokene"}` is called
- **THEN** the response is `{provider:"ordbokene", headword:"zzzqqq", candidates: []}` with HTTP 200

### Requirement: An expression candidate nests its meanings
A candidate SHALL carry:

- **`expression`**: the expression as the source prints it, with no capitalisation or final punctuation added. A source slot of alternatives `[a|b]` SHALL be written `a/b`, and the expression SHALL be one candidate.
- **`pos`**: when known, the scalar canonical PoS of the queried word inside the expression. This is the PoS of the source entry the expression is printed under, not the PoS of the phrase.
- **`meanings`**: one member per meaning the source gives the expression, in source order. Each member has:
  - `definitions`: an object keyed by language code, each value one string, holding only the languages the source has.
  - `examples`: a list of objects keyed by language code, `nb` always present, as on `/definitions`.

A meaning SHALL carry `definitions`, `examples` or both, and a meaning with neither SHALL NOT be emitted. `examples` and `definitions` SHALL be omitted when absent, never `[]` or `{}`. An explanation that is only a cross-reference to other entries ("Se: …") SHALL NOT become a definition.

A candidate SHALL NOT carry `type`, `sense`, `expression_examples`, `translations`, `audio` or `best`.

#### Scenario: One expression, two meanings
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** exactly one candidate has `expression: "ta seg inn"`, with two `meanings`:
  - `{definitions:{nb:"komme seg inn"}, examples:[{nb:"de tok seg inn gjennom vinduet"}]}`
  - `{definitions:{nb:"få igjen krefter; samle seg"}, examples:[{nb:"ta seg inn etter VM"}]}`

#### Scenario: A meaning with no examples keeps its definition
- **WHEN** `POST /expressions {query:"stille", provider:"ordbokene"}` is called
- **THEN** the candidate `den stille uke` has one meaning whose `definitions.nb` begins `uka fra palmesøndag til påskeaften`, and that meaning has no `examples` key

#### Scenario: Alternatives slot merged
- **WHEN** `POST /expressions {query:"stille", provider:"ordbokene"}` is called
- **THEN** exactly one candidate has `expression: "stille klokka etter noe/noen"`, and no `expression` contains `[` or `|`

#### Scenario: Cross-references are not meanings
- **WHEN** any ordbokene expression is returned
- **THEN** no `definitions.nb` begins with `Se:`

### Requirement: Expressions are ordered by hint, then closeness
Candidates SHALL be ordered by:
1. `pos` matching the hint first.
2. Gender matching the article in `query` first.
3. Fewer words beyond the headword first.
4. Source order.

The hint SHALL never filter: the candidate set is identical with and without it.

#### Scenario: PoS hint leads
- **WHEN** `POST /expressions {query:"stille", provider:"ordbokene", pos:"adjektiv"}` is called
- **THEN** every `pos: "adjektiv"` candidate precedes every `pos: "verb"` candidate, and the set of `expression` values equals that of the same call without `pos`

#### Scenario: Shorter first
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** `ta av` precedes `ta seg inn`

### Requirement: ordbokene serves the expressions printed in the word's own articles
For `provider=ordbokene`, the candidates SHALL be the `sub_article` nodes, at any depth, of the articles whose lemma equals `headword` by the `/definitions` exact-lemma rule. No other request SHALL be made beyond those article fetches: an expression ordbokene files under a different headword is not returned.

- `expression` SHALL be the sub-article's lemma.
- `pos` SHALL be the PoS of the article containing it.
- Each meaning SHALL be one definition node of the sub-article carrying its own explanation, by the `/definitions` node rule. Its `definitions.nb` is that node's resolved explanations, and its `examples` are the example nodes under it.

A definition no longer goes missing because it has no example.

#### Scenario: Every printed expression, no cap
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** more than 10 candidates are returned, including `ta av`, `ta for seg`, `ta seg inn` and `ta over`, and every candidate's `pos` is `verb`

#### Scenario: Meanings kept apart
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** the `ta av` candidate has at least 6 `meanings`, one of which is `{definitions:{nb:"gi ly"}, examples:[{nb:"skogen tar av for vinden"}]}`

#### Scenario: Only the word's own page
- **WHEN** `POST /expressions {query:"stille", provider:"ordbokene"}` is called
- **THEN** `stille seg`, `gå stille i dørene` and `stille vann har dypest grunn` are candidates, and `stille sitt lys under en skjeppe` (filed under `lys`) is not
