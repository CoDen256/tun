# Spec Delta

## MODIFIED Requirements

### Requirement: A candidate carries entry, definition, a scalar pos and senses
*(Amended in substance by senses-and-expressions SE2: a candidate is now one entry, PoS and gender, and holds a list of definitions.)*

A `/definitions` candidate SHALL be one `(entry, pos, gender)` group of the looked-up word, and SHALL carry:

- **`entry`**: the provider's own source-side term, with any `{…}` and `[…]` annotation groups removed and with a parenthesised complement moved to the item (Requirement: A complement is carried only where the source marks it).
- **`pos`**: when the provider supplies one, a single canonical value as a JSON string.
- **`gender`**: on a noun whose gender the provider supplies, one article string out of `en`, `ei`, `et`, `en/ei`. A source mark SHALL be mapped to that vocabulary and SHALL NOT appear as `m`, `f` or `n`.
- **`definitions`**: a non-empty list of items, each one sense, in provider order.

Every source entry, article or homograph that yields the same `entry`, `pos` and `gender` SHALL feed the same candidate.

An item SHALL carry:
- **`definition`**: an object keyed by language code (`nb`, `en`, `de`), each value a non-empty list of strings, each one synonym or explanation of this sense in that language, in source order, without case-insensitive duplicates (`sense-synonym-lists` SY1, D173). Only the languages the provider holds for this sense are present.
- **`complement`**: optional (see above).
- **`labels`**: when non-empty, a list of plain strings without brackets. These are the sense's labels, register and grammar notes and subject tags, source-side before target-side, deduplicated.
- **`examples`**: when the provider files examples under this sense, a list of objects keyed by language code. `nb` is always present. `en` or `de` appears only when the source aligns a translation of that example. Examples are in source order.

An item SHALL carry `definition`, `examples` or both, and an item with neither SHALL NOT be emitted.

A candidate SHALL NOT carry `definition`, `senses`, `labels`, `examples`, `context`, `text`, `sense`, `synonyms`, `best` or `pick` at its own level. Absent fields SHALL be omitted, never `null`, `[]` or `{}`.

Key order SHALL be: candidate `entry`, `pos`, `gender`, `definitions`; item `definition`, `complement`, `labels`, `examples`. It SHALL be re-imposed on every way out: a cold call, a cached replay and `GET /definitions/{id}` alike.

Text SHALL be returned as the source writes it. No capitalisation and no final punctuation are added. Whitespace is collapsed.

#### Scenario: Field vocabulary
- **WHEN** any `/definitions` candidate is returned by any provider
- **THEN** its keys are drawn from `entry`, `pos`, `gender`, `definitions` only, and every item's keys are drawn from `definition`, `complement`, `labels`, `examples` only

#### Scenario: One candidate per entry, PoS and gender
- **WHEN** `ordbokene` is asked for `stille`, which has two verb articles
- **THEN** exactly one candidate has `pos: "verb"`, and its `definitions` holds the items of both articles in article order

#### Scenario: Source casing is kept
- **WHEN** `ordbokene` is asked for `ta`
- **THEN** the first item's `examples` begins with `{nb: "ta tauet"}`, not `Ta tauet.`

### Requirement: Items sharing a definition value are one item
Within one candidate, on every `/definitions` and `/expressions` provider, two items SHALL be merged when they share a definition value in the same language, compared case-insensitively, and carry the same `complement` (or none). Complements that differ only in their final object slot (`noe`, `noen`, `noe/noen`, `noen/noe`) count as the same; the merged item's complement SHALL write that slot `noe/noen`. Merging is transitive. The merged item SHALL sit where its first member was. Its values per language SHALL be the union of its members' values in first-appearance order without case-insensitive duplicates, as a list and never joined, and its `labels` and `examples` SHALL be the deduplicated union in first-appearance order. Items without a definition SHALL not be merged.

#### Scenario: Transitive merge
- **WHEN** a candidate holds `{nb:"ung mann", de:"Bursche"}`, `{nb:"mann", de:"Kerl"}` and `{nb:"mann", de:["Kerl","Bursche"]}` as raw entries
- **THEN** it holds one item `{nb:["ung mann","mann"], de:["Bursche","Kerl"]}`

#### Scenario: Same spelling in two languages does not merge
- **WHEN** a candidate holds `{en:"still"}` and `{de:"still"}`
- **THEN** they stay two items

#### Scenario: noe and noen merge
- **WHEN** a candidate holds `{de:"etw. entgegennehmen", complement:"imot noe"}` and `{de:"etw. entgegennehmen", complement:"imot noen"}`
- **THEN** it holds one item with `complement: "imot noe/noen"`

#### Scenario: Different prepositions never merge
- **WHEN** a candidate holds `{en:"to stumble across something", complement:"over noe"}` and `{en:"to stumble across something", complement:"på noe"}`
- **THEN** they stay two items

## ADDED Requirements

### Requirement: Definition values are split per provider
ordbokene, lexin and kaikki SHALL split each definition value on `,` and `;`
that are not inside `( )` or `[ ]`, each part one list entry, empty parts
dropped. dict.cc and google SHALL NOT split a value; they SHALL emit the
values they already hold as list entries instead of joining them. Examples,
labels and complements SHALL never be split.

#### Scenario: ordbokene semicolons and commas
- **WHEN** `POST /definitions {query:"rett", lang:"nb", provider:"ordbokene"}` is called
- **THEN** an adjective item has `definition.nb` `["i samsvar med regler eller lover","riktig","korrekt","høvelig","passende"]`

#### Scenario: Parentheses hold
- **WHEN** `POST /definitions {query:"rett", lang:"nb", provider:"kaikki"}` is called
- **THEN** a noun item has `definition.en` `["dish","course (part of a meal)"]`

#### Scenario: dict.cc slashes inside a term survive
- **WHEN** `POST /definitions {query:"fyr", lang:"nb", provider:"dictcc_static"}` is called
- **THEN** an item has `definition.de` `["Kerl","Typ","Bursche"]`, and no list entry anywhere in any dict.cc answer ends in `jdn.` or `sb.`

#### Scenario: google synonyms
- **WHEN** `POST /definitions {query:"heim", lang:"nb", provider:"google"}` is called
- **THEN** no `definition` value contains ` / `, and an item has more than one `nb` entry
