# expressions-api Specification

## Purpose

`POST /expressions` returns the fixed expressions, idioms, related entries and compounds a dictionary prints for the queried word, each with its definitions, as a source of new notes rather than part of the queried word's own note.

## Requirements

### Requirement: Expression lookup is its own kind
The system SHALL expose `POST /expressions` accepting `{query, lang?, provider, pos?, limit?}` and returning `{provider, headword, candidates}`, plus `GET /expressions/{id}` returning the same payload. The kind SHALL be registered and SHALL use the shared lookup cache. The caller SHALL name exactly one provider.

`lang` SHALL be the language of `query`, default `nb`. A provider that does not support it SHALL reject it as an unsupported language. There is no target-language field: definitions carry every language the provider holds. `headword` SHALL be computed as `/definitions` computes it and SHALL be present on every response. A word with no expressions SHALL return `candidates: []` with HTTP 200.

Key order SHALL be `provider`, `headword`, `candidates`, re-imposed on every way out.

#### Scenario: An expression lookup
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** the response is 200 with top-level keys `provider`, `headword`, `candidates` in that order, `headword` is `ta`, and `GET` on the returned `Location` gives the same body

#### Scenario: Unknown provider is named
- **WHEN** `POST /expressions` is called with `provider: "bing"`
- **THEN** the response is a 400 naming `bing` and listing the available `expressions` providers

#### Scenario: Nothing printed
- **WHEN** `POST /expressions {query:"zzzqqq", provider:"ordbokene"}` is called
- **THEN** the response is `{provider:"ordbokene", headword:"zzzqqq", candidates: []}` with HTTP 200

### Requirement: An expression candidate has the definitions shape
A candidate SHALL be `{expression, pos?, audio?, definitions?}`, in that key order:
- `expression` is as the source prints it, with no capitalisation or final punctuation added.
- `definitions` is a list of items with exactly the `/definitions` item shape and rules (`definition` keyed by language, `complement`, `labels`, `examples`; an item with neither definition nor examples is not emitted).
- `pos` is present only when the expression is a source entry of its own with its own word class. Idioms, sub-articles and compounds SHALL carry no `pos`.
- `audio`, when present, is `true` and means the provider holds a human recording of the expression in the source language, fetchable through `/tts` with the same provider. No audio is fetched by this kind.
- A candidate with no items SHALL be returned without a `definitions` key.

A candidate SHALL NOT carry `type`, `sense`, `meanings`, `expression_examples`, `translations` or `best`.

#### Scenario: Field vocabulary
- **WHEN** any `/expressions` candidate is returned
- **THEN** its keys are drawn from `expression`, `pos`, `audio`, `definitions` only, and its items' keys from `definition`, `complement`, `labels`, `examples` only

#### Scenario: Bare candidate
- **WHEN** `POST /expressions {query:"stille", provider:"lexin"}` is called
- **THEN** `{expression:"stillestående"}` is a candidate with no other keys

### Requirement: Expressions are ordered by PoS tier, gender, richness and length
Candidates SHALL be ordered by the following keys, major first:
1. **PoS tier.** With a `pos` hint: `pos` equal to the hint, then no `pos`, then another `pos`. Without a hint, this key has no effect.
2. **Gender.** Gender matching the article in `query`, where known.
3. **Richness.** At least one item with `examples`, then items with `definition` only, then no `definitions`.
4. **Length.** Fewer words beyond `headword` first.
5. **Source order.**

`limit`, when given, SHALL cap the number of candidates after ordering. Ordering and `limit` SHALL be applied after the cache read and SHALL NOT be part of the cache identity. The hint SHALL never filter.

#### Scenario: Bare compounds sit between matching and other PoS
- **WHEN** `POST /expressions {query:"stille", provider:"lexin", pos:"verb"}` is called
- **THEN** every `pos: "verb"` candidate precedes `stillestående`, which precedes every candidate with a `pos` other than `verb`

#### Scenario: Without a hint, bare candidates come last
- **WHEN** `POST /expressions {query:"stille", provider:"lexin"}` is called
- **THEN** no candidate without `definitions` precedes a candidate with `definitions`

#### Scenario: Hint never filters
- **WHEN** the same call is made with and without `pos: "adjektiv"`
- **THEN** both responses hold the same set of `expression` values

#### Scenario: Limit
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene", limit: 3}` is called
- **THEN** exactly 3 candidates are returned, equal to the first 3 of the call without `limit`

### Requirement: ordbokene serves the expressions printed in the word's own articles
For `provider=ordbokene`, the candidates SHALL be the `sub_article` nodes, at any depth, of the articles whose lemma equals `headword` by the `/definitions` exact-lemma rule. No request SHALL be made beyond those article fetches.
- `expression` SHALL be the sub-article's lemma, with an alternatives slot `[a|b]` written `a/b`, as one candidate.
- Each definition node of the sub-article with its own explanation SHALL be one item, by the `/definitions` node rule.
- An explanation that is only a "Se: …" cross-reference SHALL NOT become a definition.

#### Scenario: Every printed expression, no pos
- **WHEN** `POST /expressions {query:"ta", provider:"ordbokene"}` is called
- **THEN** more than 10 candidates are returned, including `ta av`, `ta for seg`, `ta seg inn` and `ta over`, and none carries `pos`

#### Scenario: One expression, two definitions
- **WHEN** the same call is made
- **THEN** exactly one candidate has `expression: "ta seg inn"`, and its `definitions` is `[{definition:{nb:"komme seg inn"}, examples:[{nb:"de tok seg inn gjennom vinduet"}]}, {definition:{nb:"få igjen krefter; samle seg"}, examples:[{nb:"ta seg inn etter VM"}]}]`

#### Scenario: A definition with no examples is kept
- **WHEN** `POST /expressions {query:"stille", provider:"ordbokene"}` is called
- **THEN** `den stille uke` has an item whose `definition.nb` begins `uka fra palmesøndag til påskeaften` and that has no `examples`

#### Scenario: Slots merged, cross-references dropped, own page only
- **WHEN** the same call is made
- **THEN** exactly one candidate is `stille klokka etter noe/noen`, no `expression` contains `[` or `|`, no `definition.nb` begins `Se:`, and `stille sitt lys under en skjeppe` is absent

### Requirement: lexin serves related entries, idioms and compounds
For `provider=lexin`, from the one search the lookup makes:

- **Related entries.** These are entries whose oppslagsord, with `~` removed and a parenthesised group moved to `complement`, is not `headword` but contains it as whole words, or whose `~`-separated part equals it.
  - They are grouped by `(expression, pos)`, one item per entry, by the `/definitions` lexin item rule.
  - They carry their own `pos`.
- **Idioms** (`idi`) of the exact-headword entries.
  - The text before the final balanced parenthesised group is `expression`, and the group's content is the item's `definition.nb`.
  - An idiom without such a group is a candidate without `definitions`.
  - Idioms carry no `pos`.
- **Compounds** (`sms`) of the exact-headword entries.
  - Each is one candidate with `~` and a trailing inflection tail removed, deduplicated.
  - They carry no `pos` and no `definitions`.

#### Scenario: Related entries with their own pos and complement
- **WHEN** `POST /expressions {query:"stille", provider:"lexin"}` is called
- **THEN** `stille opp` is one candidate with `pos: "verb"` and two items, the second carrying `complement: "for"`, and `framstille` is a candidate with `pos: "verb"`

#### Scenario: Idioms without pos
- **WHEN** the same call is made
- **THEN** `{expression:"ti stille!", definitions:[{definition:{nb:"vær stille!"}}]}` is a candidate, with no `pos`

#### Scenario: Idiom with no meaning
- **WHEN** `POST /expressions {query:"ta", provider:"lexin"}` is called
- **THEN** `{expression:"ta det som det kommer"}` is a candidate with no other keys

#### Scenario: Compounds as bare candidates
- **WHEN** `POST /expressions {query:"stille", provider:"lexin"}` is called
- **THEN** `stillestående`, `stilletiende` and `stillbilde` are candidates, none contains `~`, and none has `pos` or `definitions`

### Requirement: kaikki serves the derived terms of the word's own entries
For `provider=kaikki`, the candidates SHALL be the `derived` items of the entries whose word equals `headword`. No containment search over other headwords SHALL be made.
- A **multi-word** `derived` item (one that contains `headword` as whole words and is not `headword` itself) that is itself a kaikki entry SHALL be filled from that entry by the `/definitions` kaikki item rules. It carries the entry's `pos` when that is a canonical value, and no `pos` for `phrase` or `proverb`.
- Any other `derived` item — including a single-word compound or derivation that has a kaikki entry of its own (`loddrett`, `vannrett`, `godta`) — SHALL be a bare candidate.
- Duplicates SHALL collapse to the richest form.
- A candidate whose text does not contain `headword`, or an inflected form of it, case-insensitively as a word or inside a compound, SHALL NOT be returned. Text from ` = ` onward SHALL be removed (`sense-synonym-lists` SY4).

#### Scenario: Derived entry filled in
- **WHEN** `POST /expressions {query:"rett", provider:"kaikki"}` is called
- **THEN** `rett og slett` is a candidate with `pos: "adverb"` and an item whose `definition.en` is `plainly and simply, quite simply`, and `loddrett` and `vannrett` are bare candidates

#### Scenario: Not listed, not returned
- **WHEN** the same call is made
- **THEN** `holde tunga rett i munnen` is not a candidate

#### Scenario: English glosses are not expressions
- **WHEN** `POST /expressions {query:"falle", lang:"nb", provider:"kaikki"}` is called
- **THEN** none of `fall`, `fallen`, `ramshackle`, `noen`, `be discontinued`, `break down`, `turn out well` is a candidate, `forfalle` and `falle bort` are, and `falleferdig` is a candidate with no ` = ` in its text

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

### Requirement: dict.cc <…> marks are annotation groups
For `provider=dictcc_api` and `provider=dictcc_static`, a `<…>` group in a dict.cc term (an abbreviation or symbol mark, `gull <Au>`) SHALL be an annotation group exactly like `{…}` and `[…]`: removed before any headword comparison and from every emitted text. Its content SHALL be kept as a label of the item.

#### Scenario: gull is not its own expression
- **WHEN** `POST /expressions {query:"gull", provider:"dictcc_api"}` is called
- **THEN** no candidate's `expression` is `gull <Au>` or `gull`
