## ADDED Requirements

### Requirement: dict.cc's parenthesized complement tail is kept as an optional complement
A dict.cc term that reads `<headword> (<tail>)`, where `<tail>` is a
preposition followed by the object slot `noe`, `noen`, `noe/noen` or
`noen/noe`, SHALL be a sense of the headword whose item carries
`complement: "(<tail>)"`, parentheses included. This SHALL hold on
`/definitions` and `/expressions` for both dict.cc providers.

#### Scenario: ta farvel
- **WHEN** `/definitions` is called with `{query: "ta farvel", lang: "nb", provider: "dictcc_static"}`
- **THEN** the item whose German definition is `sich (von jdm./etw.) verabschieden` carries `complement: "(med noen/noe)"`
- **AND** a separate item carries `complement: "med noen/noe"` with `von jdm./etw. Abschied nehmen`

#### Scenario: A non-complement parenthesis is unchanged
- **WHEN** a dict.cc term's parenthesized group is not a preposition plus an object slot
- **THEN** the item is built as it was before this change

### Requirement: ordbokene candidates name the article's other spellings
An ordbokene `/definitions` candidate SHALL carry `variants`, the lemmas of
the same ordbokene article other than the matched one, in ordbokene's order,
without a leading `å`, deduplicated. It SHALL omit the field when there are
none. Lemmas of other articles SHALL NOT be reported, even when an
explanation links to them.

#### Scenario: lyve
- **WHEN** `/definitions` is called with `{query: "lyve", lang: "nb", provider: "ordbokene"}`
- **THEN** the verb candidate carries `variants: ["juge", "ljuge", "lyge"]`

#### Scenario: Querying a variant
- **WHEN** `/definitions` is called with `{query: "lyge", lang: "nb", provider: "ordbokene"}`
- **THEN** the verb candidate carries `variants: ["lyve", "juge", "ljuge"]`

#### Scenario: A linked synonym is not a variant
- **WHEN** `/definitions` is called with `{query: "vedlegge", lang: "nb", provider: "ordbokene"}`
- **THEN** no candidate's `variants` contains `legge ved`
