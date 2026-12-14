# Spec Delta

## MODIFIED Requirements

### Requirement: dict.cc serves its multi-word entries containing the word
For `provider=dictcc_api` and `provider=dictcc_static`, the candidates SHALL be the dict.cc entries whose Norwegian term contains `headword` as whole words and consists of two or more words, matched after every `[…]` and `{…}` annotation group is removed. A term that, so cleaned and with a leading `å` removed, equals `headword` SHALL NOT be a candidate. On `lang: "nb"` both NO-EN and NO-DE SHALL be read.

A term that `definitions-api` makes a sense of `headword` (Requirement: dict.cc complement entries are senses of the headword: `<headword> noe|noen|noe/noen|noen/noe` or `<headword> <preposition> noe|…`) SHALL NOT be a candidate. A term whose word after `headword` is not a preposition (`å stille opp noe` for `stille`) remains a candidate.

When a candidate term ends in a complement tail (as defined in `definitions-api`, Requirement: dict.cc complement entries are senses of the headword) and something other than `headword` remains before it, the tail SHALL be removed from `expression` and carried as that item's `complement`: `å ta opp noe` is the expression `å ta opp` with an item of `complement: "noe"`; `å ta seg av noe` is `å ta seg` with `complement: "av noe"`. Entries whose stripped `expression` is the same SHALL be one candidate, with one item per distinct complement (and the uncomplemented entries' item, if any). A term with an object anywhere but the end (`å stille noe til rådighet`) is unchanged.

`expression` SHALL be the Norwegian term as dict.cc writes it, with annotation groups removed and whitespace collapsed. Its casing, punctuation and ` / ` spacing are kept. Entries with the same `expression` SHALL be one candidate. Its entries **without** a Norwegian gloss SHALL form **one** item:
- `definition.en` is the English targets and their glosses, joined with `/`.
- `definition.de` is the German targets and their glosses, joined with `/`.
- `labels` is the union of the context labels on both sides, deduplicated, Norwegian-side brackets first.

An entry **with** a Norwegian gloss (`å gå bort [dø]`) names a sense and SHALL be an item of its own, carrying the gloss in `definition.nb` (Requirement: dict.cc glosses are definition values, in `definitions-api`). Items then merge per Requirement: Items sharing a definition value are one item, in `definitions-api`.

#### Scenario: A glossed entry is its own sense
- **WHEN** `POST /expressions {query:"gå", provider:"dictcc_static"}` is called
- **THEN** `å gå bort` has an item with `definition.nb` `dø`, `definition.en` containing `to pass away` and `definition.de` `dahinscheiden`, and a separate item with `definition.en` `to walk away`

`pos` SHALL be dict.cc's word class mapped to the canonical vocabulary, and absent for its untyped entries.

`dictcc_api` SHALL set `audio: true` when any contributing entry has a human Norwegian recording, read from one batched recordings call per pair. `dictcc_static` SHALL never set `audio`.

#### Scenario: Previously missing entries are present
- **WHEN** `POST /expressions {query:"stille", provider:"dictcc_api"}` is called
- **THEN** the candidates include `å stille om til noe`, `å stå stille i lufta / luften`, `å sette / stille sitt lys under en skjeppe` and `Stille vann har dypest grunn.`

#### Scenario: English and German in one item
- **WHEN** the same call is made
- **THEN** `Sitt stille!` has exactly one item `{definition:{en:"Sit still!", de:"Sitz still!"}}`, and `å stille om` has one item whose `definition.de` is `umschalten/umstellen`

#### Scenario: Labels merged
- **WHEN** the same call is made
- **THEN** `Stille vann har dypest grunn.` has `labels: ["proverb"]` once, not twice

#### Scenario: Audio flag only from the API
- **WHEN** `POST /expressions {query:"stille", provider:"dictcc_api"}` is called
- **THEN** `å stille om` carries `audio: true`, and no candidate of the same call with `provider:"dictcc_static"` carries `audio`

#### Scenario: Gloss-only matches excluded
- **WHEN** `POST /expressions {query:"lys", provider:"dictcc_static"}` is called
- **THEN** no candidate is `blid` (whose only `lys` is inside its `[lys og varm]` gloss)

#### Scenario: Complement entries are senses, not expressions
- **WHEN** `POST /expressions {query:"banne", provider:"dictcc_api"}` is called
- **THEN** no candidate is `å banne over noen/noe`, and `Det kan du banne på!` is still a candidate

#### Scenario: Particle verbs stay expressions
- **WHEN** `POST /expressions {query:"stille", provider:"dictcc_api"}` is called
- **THEN** `å stille opp noe` is a candidate

#### Scenario: Object slot moves to the complement
- **WHEN** `POST /expressions {query:"ta", provider:"dictcc_static"}` is called
- **THEN** a candidate `å ta opp` holds an item `{complement:"noe", definition.de:"etw. aufnehmen"}` and an item `{complement:"noe (med noen)", definition.nb:"bringe frem noe til drøfting", definition.de:"etw. (jdm. gegenüber) ansprechen/thematisieren"}`, and no candidate's `expression` is `å ta opp noe`

#### Scenario: Preposition plus object after a reflexive
- **WHEN** the same call is made
- **THEN** a candidate `å ta seg` holds an item with `complement: "av noe"`, and the candidate `å ta igjen` holds an item with `complement: "noen"`
