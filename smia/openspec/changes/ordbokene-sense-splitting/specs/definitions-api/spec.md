# Spec Delta

## MODIFIED Requirements

### Requirement: Definition values are split per provider
lexin and kaikki SHALL split each definition value on `,` and `;` that are not
inside `( )` or `[ ]`. ordbokene SHALL split each explanation on `;` that is
not inside `( )` or `[ ]`, and SHALL NOT split on `,`. Each part SHALL be one
list entry, empty parts dropped. dict.cc and google SHALL NOT split a value;
they SHALL emit the values they already hold as list entries instead of joining
them. Examples, labels and complements SHALL never be split.

#### Scenario: ordbokene semicolons and commas
- **WHEN** `POST /definitions {query:"en plante", lang:"nb", provider:"ordbokene"}` is called
- **THEN** a noun item has `definition.nb` `["levende organisme med rot, stengel eller stamme og blader","urt, busk eller tre"]`

#### Scenario: Parentheses hold
- **WHEN** `POST /definitions {query:"rett", lang:"nb", provider:"kaikki"}` is called
- **THEN** a noun item has `definition.en` `["dish","course (part of a meal)"]`

#### Scenario: kaikki still splits commas
- **WHEN** `POST /definitions {query:"falle", lang:"nb", provider:"kaikki"}` is called
- **THEN** an item has `definition.en` `["to fall","die"]`

#### Scenario: dict.cc slashes inside a term survive
- **WHEN** `POST /definitions {query:"fyr", lang:"nb", provider:"dictcc_static"}` is called
- **THEN** an item has `definition.de` `["Kerl","Typ","Bursche"]`, and no list entry anywhere in any dict.cc answer ends in `jdn.` or `sb.`

#### Scenario: google synonyms
- **WHEN** `POST /definitions {query:"heim", lang:"nb", provider:"google"}` is called
- **THEN** no `definition` value contains ` / `, and an item has more than one `nb` entry

### Requirement: Items sharing a definition value are one item
Within one candidate, on every `/definitions` and `/expressions` provider except `ordbokene`, two items SHALL be merged when they share a definition value in the same language, compared case-insensitively, and carry the same `complement` (or none). Complements that differ only in their final object slot (`noe`, `noen`, `noe/noen`, `noen/noe`) count as the same; the merged item's complement SHALL write that slot `noe/noen`. Merging is transitive. The merged item SHALL sit where its first member was. Its values per language SHALL be the union of its members' values in first-appearance order without case-insensitive duplicates, as a list and never joined, and its `labels` and `examples` SHALL be the deduplicated union in first-appearance order. Items without a definition SHALL not be merged.

For `provider=ordbokene`, items SHALL NOT be merged for sharing a definition value, on either kind.

#### Scenario: Transitive merge
- **WHEN** a candidate of another provider holds `{nb:"ung mann", de:"Bursche"}`, `{nb:"mann", de:"Kerl"}` and `{nb:"mann", de:["Kerl","Bursche"]}` as raw entries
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

#### Scenario: ordbokene senses with an equal value stay apart
- **WHEN** two ordbokene definition nodes of one candidate both yield `["urt"]` with different examples
- **THEN** the candidate holds two items

### Requirement: ordbokene relation placeholders are expanded
For `provider=ordbokene` on `/definitions` and `/expressions`, the `relation` placeholder `el` ("eller") SHALL resolve to `/`, with the whitespace on both sides removed so the alternatives are joined directly (`motsi/spotte`). Any other placeholder that carries an `id` and neither text nor lemmas, whatever its type, SHALL resolve to its expansion in ordbokene's published concepts table, or to the id itself when the table has none. It SHALL never resolve to an empty string.

#### Scenario: Alternatives joined by a slash
- **WHEN** `POST /expressions {query:"banne", provider:"ordbokene"}` is called
- **THEN** `banne i kirken` has `definition.nb` `["motsi/spotte en autoritet/noe hellig"]`

#### Scenario: A grammar placeholder
- **WHEN** `ordbokene` is asked for `dyr`
- **THEN** the `adjektiv` candidate holds an item with `definition.nb` `["brukt som adverb"]` whose `examples` contain `{nb:"bøte dyrt for noe"}`, and no `definition.nb` entry is `brukt som`

## ADDED Requirements

### Requirement: ordbokene drops comparison pointers
For `provider=ordbokene` on `/definitions` and `/expressions`, a definition part that starts with `jamfør` or `til forskjell fra` after placeholder resolution, compared case-insensitively, SHALL be dropped whole, the words it points at included. The same words inside a part SHALL be left as they are.

#### Scenario: til forskjell fra
- **WHEN** `ordbokene` is asked for `en plante`
- **THEN** no `definition.nb` entry contains `til forskjell fra`, and an item has `definition.nb` `["mindre plante med ikke-treaktig stengel","urt"]`

#### Scenario: jamfør with several references
- **WHEN** `ordbokene` is asked for `god`
- **THEN** an item has `definition.nb` `["brukt i hilsen eller ønske"]`, and no entry anywhere contains `jamfør` or `god kveld`

### Requirement: One ordbokene definition node is one item
For `provider=ordbokene`, a definition node SHALL be one item when it carries at least one explanation of its own, and SHALL be recursed into rather than emitted when it carries none. Items are grouped into candidates by entry, PoS and gender.

`definition.nb` SHALL be the list of the node's explanations, in source order, under these rules:
- Placeholders are resolved, whitespace is collapsed, and each explanation is split per Requirement: Definition values are split per provider.
- A reference resolves to the referenced lemma alone.
- An explanation with a placeholder count mismatch is dropped.
- A cross-reference-only definition is kept, with the referenced lemma as its text.
- A colon with nothing after it is removed.

`examples` SHALL be the `example` nodes directly under that node, each `{nb: …}`, with placeholders filled from the quote's own items; an example with a count mismatch is skipped. A node left without definition text SHALL be an item holding its examples only, or no item when it has none.

A note that the word is used as another part of speech (`brukt som adverb`, with or without text of its own) SHALL be ordinary definition text. Its item SHALL stay in the candidate of its own article's part of speech. It SHALL NOT borrow the enclosing node's definition, and no candidate SHALL be created for the part of speech the note names.

Articles with the same lemma, PoS and gender (homographs) SHALL feed one candidate, keeping article and definition order. A `sub_article` SHALL contribute nothing on this kind.

#### Scenario: Two senses sharing a word stay two items
- **WHEN** `ordbokene` is asked for `en plante`
- **THEN** the `substantiv` candidate's `definitions` are, in order, items with `definition.nb` `["levende organisme med rot, stengel eller stamme og blader","urt, busk eller tre"]`, `["mindre plante med ikke-treaktig stengel","urt"]`, `["ung vekst til å plante ut"]` and `["brukt spøkefullt: avkom, pode"]`

#### Scenario: Items carry their examples
- **WHEN** `ordbokene` is asked for `stille`
- **THEN** the `verb` candidate holds an item `{definition:{nb:["legge fram"]}, examples:[{nb:"stille et spørsmål"},{nb:"stille betingelser"},{nb:"legen har stilt en diagnose"}]}`

#### Scenario: A sense without examples is still an item
- **WHEN** `ordbokene` is asked for `ta`
- **THEN** the one `verb` candidate has 21 or more items, at least one of which has `definition` and no `examples`

#### Scenario: A bare note stays with its article
- **WHEN** `ordbokene` is asked for `stille`
- **THEN** the `adjektiv` candidate holds an item with `definition.nb` `["brukt som adverb"]` whose `examples` contain `{nb:"snøen falt tett og stille"}`, the `verb` candidate holds an item with `definition.nb` `["brukt som adjektiv"]`, and no candidate has `pos: "adverb"`

#### Scenario: A note with text of its own is kept whole
- **WHEN** `ordbokene` is asked for `god`
- **THEN** the `adjektiv` candidate holds `{definition:{nb:["brukt som adverb: i høy grad"]}, examples:[{nb:"da han hørte det, ble han godt forbannet"}]}`

#### Scenario: Expressions are not definitions of the word
- **WHEN** `ordbokene` is asked for `fyr`
- **THEN** no candidate's `entry` is `ta fyr`, `gi fyr` or `i fyr og flamme`

### Requirement: ordbokene gender and prefixes come from its published data
For `provider=ordbokene`, the candidate's `gender` SHALL be derived from the lemma's paradigm tags:
- masculine → `en`
- feminine → `ei`
- neuter → `et`
- feminine and masculine → `en/ei`

A non-noun SHALL carry no `gender`.

The leading `… :` prefix of an explanation SHALL stay in `definition.nb`, colon included, in ordbokene's wording with abbreviations expanded from its concepts table. No ordbokene item SHALL carry `labels`.

#### Scenario: Gender from the paradigm
- **WHEN** `ordbokene` is asked for `fyr`
- **THEN** a candidate with `gender: "en"` holds an item with `definition.nb` `["mann, kar"]`, and a candidate with `gender: "et"` holds the lighthouse item

#### Scenario: Prefix kept in the text
- **WHEN** `ordbokene` is asked for `stille`
- **THEN** a `substantiv` candidate with `gender: "et"` holds `{definition:{nb:["i norsk folkemusikk: måte å stemme en fele på"]}, examples:[{nb:"slåtten går på et spesielt stille"}]}`

#### Scenario: The ordering layer is unchanged
- **WHEN** `ordbokene` is asked for `et fyr`
- **THEN** the first candidate has `gender: "et"`

## REMOVED Requirements

### Requirement: An ordbokene candidate is one definition node
**Reason**: It moved `brukt som <pos>` notes into another part of speech's candidate and borrowed the enclosing definition. The operator wants the note kept as ordbokene prints it.
**Migration**: Replaced by Requirement: One ordbokene definition node is one item. Cached ordbokene answers are purged on deploy.

### Requirement: ordbokene labels and the article come from its published data
**Reason**: It moved `… :` prefixes into `labels`, which stabbur does not store.
**Migration**: Replaced by Requirement: ordbokene gender and prefixes come from its published data. ordbokene items carry no `labels`.
