## ADDED Requirements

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
