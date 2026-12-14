# Spec Delta

## ADDED Requirements

### Requirement: dict.cc output carries no gender mark
For `provider=dictcc_api` and `provider=dictcc_static` on `/definitions` and `/expressions`, no emitted value in any language, no `labels` entry and no `entry`/`expression` SHALL contain a `{…}` group. A `{…}` group nested inside a `[…]` bracket SHALL be removed before the bracket is classified as gloss or context (`[Kerl {m}, Bursche {m}]` → glosses `Kerl`, `Bursche`). The source side's own `{…}` stays the candidate's `gender`, as before.

#### Scenario: Nested gender marks
- **WHEN** a dict.cc row's German side is `Typ {m} [ugs.] [Kerl {m}, Bursche {m}]`
- **THEN** the item's `definition.de` is `Typ/Kerl/Bursche` and no value or label contains `{`

#### Scenario: Survey
- **WHEN** `dictcc_api` is asked for `fyr`, `mann`, `gutt`, `bok` and `hus` on `/definitions` and `/expressions`
- **THEN** no value, label, `entry` or `expression` in any answer contains `{`

### Requirement: dict.cc <…> marks are annotation groups
For `provider=dictcc_api` and `provider=dictcc_static`, a `<…>` group in a dict.cc term (an abbreviation or symbol mark, `gull <Au>`) SHALL be an annotation group exactly like `{…}` and `[…]`: removed before any headword comparison and from every emitted text. Its content SHALL be kept as a label of the item.

#### Scenario: gull answers
- **WHEN** `dictcc_api` is asked for `gull`
- **THEN** a `substantiv` candidate with `entry` `gull` holds an item with `definition.en` `gold` and `definition.de` `Gold`, whose `labels` contain `Au`, and no value anywhere contains `<`

### Requirement: dict.cc complement entries are senses of the headword
For `provider=dictcc_api` and `provider=dictcc_static`, an entry whose cleaned source term is `headword` followed by a tail of the form `OBJ` or `P OBJ` SHALL contribute to `headword`'s candidates as an item with `complement` = that tail as dict.cc writes it. `OBJ` is one of `noe`, `noen`, `noe/noen`, `noen/noe`. `P` is one word that is not an adverb-only particle (`opp`, `ned`, `fram`, `frem`, `inn`, `ut`, `igjen`, `bort`, `tilbake`, `hjem`, …; the list is the builder's and may be extended). No other tail SHALL qualify.

#### Scenario: Preposition and object
- **WHEN** `dictcc_api` is asked for `banne`
- **THEN** the `verb` candidate holds `{definition:{de:"jdn./etw. verfluchen/über jdn./etw. fluchen"}, complement:"over noen/noe"}` beside the `fluchen` item

#### Scenario: Adverb particle is a different verb
- **WHEN** `dictcc_api` is asked for `stille`
- **THEN** no item carries a `complement` starting with `opp`

#### Scenario: The particle verb's own object
- **WHEN** `dictcc_api` is asked for `stille opp`
- **THEN** an item carries `complement: "noe"` with `definition.de` `etw. aufstellen`

#### Scenario: Longer tails do not qualify
- **WHEN** `dictcc_api` is asked for `stille`
- **THEN** no item's `complement` is `noe til rådighet` or `seg tvilende til noe`

### Requirement: ordbokene drops "Se:" navigation on definitions
For `provider=ordbokene` on `/definitions`, an explanation reading `Se: …` SHALL be dropped, as on `/expressions`. Neither `Se` nor the referenced lemma SHALL appear in `labels` or `definition`.

#### Scenario: banne på
- **WHEN** `ordbokene` is asked for `banne på`
- **THEN** its item is `{definition:{nb:"være sikker på"}, examples:[{nb:"det kan du banne på"}]}`, with no `labels`

### Requirement: ordbokene relation placeholders are expanded
For `provider=ordbokene` on `/definitions` and `/expressions`, the `relation` placeholder `el` ("eller") SHALL resolve to `/`, with the whitespace on both sides removed so the alternatives are joined directly (`motsi/spotte`). Any other `relation` id SHALL resolve to its expansion in ordbokene's published concepts table, as an abbreviation does. A relation SHALL never resolve to an empty string.

#### Scenario: Alternatives joined by a slash
- **WHEN** `POST /expressions {query:"banne", provider:"ordbokene"}` is called
- **THEN** `banne i kirken` has `definition.nb` `motsi/spotte en autoritet/noe hellig`

## MODIFIED Requirements

### Requirement: An ordbokene candidate is one definition node
*(Amended by SE7: a definition node is now one item, and items are grouped into candidates by entry, PoS and gender.)*

For `provider=ordbokene`, a definition node SHALL be one item when it carries at least one explanation of its own, and SHALL be recursed into rather than emitted when it carries none.

`definition.nb` SHALL be the node's explanations under the existing rules:
- Placeholders are resolved, the parts joined with `; ` and whitespace collapsed.
- A reference resolves to the referenced lemma alone.
- An explanation with a placeholder count mismatch is dropped.
- A node whose every explanation is dropped yields no item.
- A cross-reference-only definition is kept, with the referenced lemma as its text.

`examples` SHALL be the `example` nodes directly under that node, each `{nb: …}`, with placeholders filled from the quote's own items; an example with a count mismatch is skipped.

A part-of-speech switch note is an explanation that starts `brukt som <pos>` or `brukt <pos>`, where `<pos>` maps to the canonical vocabulary (abbreviations such as `adv` included), followed by a colon, a semicolon or nothing. A sub-node carrying such a note SHALL yield an item placed in the candidate of the part of speech the note names, holding the sub-node's examples. Its `definition` SHALL be the text after the note when there is any (`brukt som adverb: i høy grad` → `i høy grad`), and otherwise the enclosing node's `definition`. The note text SHALL appear in no field, `labels` included. An explanation that merely contains `brukt som` followed by something that is not a part of speech (`brukt som sarkastisk kommentar`) is an ordinary explanation.

Articles with the same lemma, PoS and gender (homographs) SHALL merge into one candidate, keeping article and definition order. A `sub_article` SHALL contribute nothing on this kind.

#### Scenario: Items carry their examples
- **WHEN** `ordbokene` is asked for `stille`
- **THEN** the `verb` candidate holds an item `{definition:{nb:"legge fram"}, examples:[{nb:"stille et spørsmål"},{nb:"stille betingelser"},{nb:"legen har stilt en diagnose"}]}`

#### Scenario: A sense without examples is still an item
- **WHEN** `ordbokene` is asked for `ta`
- **THEN** the one `verb` candidate has 21 or more items, at least one of which has `definition` and no `examples`

#### Scenario: Used as adverb lands in the adverb candidate
- **WHEN** `ordbokene` is asked for `stille`
- **THEN** an `adverb` candidate holds an item with `definition.nb` `uten bråk og uro; lydløs` whose `examples` contain `{nb:"snøen falt tett og stille"}`, and no value anywhere contains `brukt som`

#### Scenario: Expressions are not definitions of the word
- **WHEN** `ordbokene` is asked for `fyr`
- **THEN** no candidate's `entry` is `ta fyr`, `gi fyr` or `i fyr og flamme`

#### Scenario: Switch note without a colon
- **WHEN** `ordbokene` is asked for `fast`
- **THEN** an `adverb` candidate holds an item with `definition.nb` `som ikke kan flyttes` whose `examples` contain `{nb:"det står fast"}`, and no value anywhere is `brukt som adverb`

#### Scenario: Switch note with its own definition
- **WHEN** `ordbokene` is asked for `god`
- **THEN** an `adverb` candidate holds `{definition:{nb:"i høy grad"}, examples:[{nb:"da han hørte det, ble han godt forbannet"}]}`, and no `labels` anywhere contains `brukt som adverb`

#### Scenario: Not a part of speech
- **WHEN** `ordbokene` is asked for `vel`
- **THEN** an item's `definition.nb` is `brukt som sarkastisk kommentar`

### Requirement: dict.cc matches the headword exactly, never a superset
For `provider=dictcc_api` and `provider=dictcc_static`, an entry SHALL contribute only when its source-language side — with every `{…}` and `[…]` group, a leading `å `, a leading `en`/`ei`/`et`, surrounding whitespace, punctuation and letter case removed — **equals** the request's `headword`. An entry whose source side merely contains the headword SHALL NOT contribute, with the one exception of Requirement: dict.cc complement entries are senses of the headword.

Particles are significant: `stille` SHALL NOT match `stille opp`, and `stille opp` SHALL NOT match `stille`.

This is deliberately **not** `/tts`'s containment rule (`tts-afterfixes` TA7). The translation of a longer phrase is not a translation of the word inside it.

#### Scenario: Phrases and sentences dropped
- **WHEN** `dictcc_api` is asked for `fyr`
- **THEN** no item's `definition` value is `Fire away!`, `to catch fire` or `Have you got a light?`

#### Scenario: Supersets are not offered
- **WHEN** `dictcc_api` is asked for `stille`
- **THEN** no candidate's `entry` is `stille om`, `stille opp` or `stille ut`

#### Scenario: Multiword query matches its own entry
- **WHEN** `dictcc_api` is asked for `stille ut`
- **THEN** a candidate whose `entry` is `stille ut` is returned, holding an item whose `definition.en` is `to feature`

#### Scenario: A complement entry is not a superset
- **WHEN** `dictcc_api` is asked for `banne`
- **THEN** the `verb` candidate holds an item with `complement: "over noen/noe"`, and still no candidate's `entry` is `banne over noen/noe`

### Requirement: A complement is carried only where the source marks it
An item MAY carry `complement`, a string naming the preposition or particle the sense requires, and on dict.cc also its object slot. A provider SHALL fill it only from a structural mark in its source, such as LEXIN's parenthesised group in an oppslagsord, or dict.cc's object slot (`noe`, `noen`, `noe/noen`, `noen/noe`) after the headword, optionally preceded by one preposition. It SHALL NOT be inferred from example text, and SHALL be omitted when the source has no such mark.

#### Scenario: Marked complement
- **WHEN** `lexin` is asked for `stille opp`
- **THEN** exactly one item carries `complement: "for"`

#### Scenario: Unmarked preposition is not inferred
- **WHEN** `lexin` is asked for `glad`, whose entries show `i` and `for` only inside examples
- **THEN** no item carries `complement`

#### Scenario: dict.cc object slot is a mark
- **WHEN** `dictcc_api` is asked for `komme`
- **THEN** an item carries `complement: "på noe"` with `definition.de` `auf etw. kommen`

### Requirement: Items sharing a definition value are one item
Within one candidate, on every `/definitions` and `/expressions` provider, two items SHALL be merged when they share a definition value in the same language, compared case-insensitively, and carry the same `complement` (or none). Complements that differ only in their final object slot (`noe`, `noen`, `noe/noen`, `noen/noe`) count as the same; the merged item's complement SHALL write that slot `noe/noen`. Merging is transitive. The merged item SHALL sit where its first member was. Its values per language SHALL be joined with `/` in first-appearance order without duplicates, and its `labels` and `examples` SHALL be the deduplicated union in first-appearance order. Items without a definition SHALL not be merged.

#### Scenario: Transitive merge
- **WHEN** a candidate holds `{nb:"ung mann", de:"Bursche"}`, `{nb:"mann", de:"Kerl"}` and `{nb:"mann", de:"Kerl/Bursche"}` as raw entries
- **THEN** it holds one item `{nb:"ung mann/mann", de:"Bursche/Kerl"}`

#### Scenario: Same spelling in two languages does not merge
- **WHEN** a candidate holds `{en:"still"}` and `{de:"still"}`
- **THEN** they stay two items

#### Scenario: noe and noen merge
- **WHEN** a candidate holds `{de:"etw. entgegennehmen", complement:"imot noe"}` and `{de:"etw. entgegennehmen", complement:"imot noen"}`
- **THEN** it holds one item with `complement: "imot noe/noen"`

#### Scenario: Different prepositions never merge
- **WHEN** a candidate holds `{en:"to stumble across something", complement:"over noe"}` and `{en:"to stumble across something", complement:"på noe"}`
- **THEN** they stay two items

### Requirement: dict.cc glosses are definition values
A dict.cc `[…]` bracket that is not a register label SHALL be classified as a **gloss** (another word for the entry) or **context**. A gloss SHALL be a definition value: on the Norwegian side in `definition.nb`, on the target side in that pair's language, split on commas. Context SHALL stay in `labels`. This applies to `/definitions` and `/expressions` alike.

A bracket SHALL be a gloss only when every comma-separated part is one to five words of letters (an inner hyphen or apostrophe allowed) with no dot, digit, `+`, `{`, `:` or parenthesis; the first word is not an article, pronoun, preposition or adverb such as `et`, `noen`, `for`, `a`, `sth`, `jdn`, `auch`; no word is capitalised on the Norwegian and English sides; no capitalised word is followed by a lower-case one on the German side; and the part is not a known context or category word (`stjernebilde`, `sjakk`, `Schach`, `food`, `veraltend`, …). The lists are the builder's and may be extended; a wrong classification moves a word between `labels` and `definition`, and never drops it.

#### Scenario: A Norwegian gloss
- **WHEN** `dictcc_api` is asked for `fyr`
- **THEN** no `labels` list contains `mann`, `brann` or `fyrtøy`, and items carry them as `definition.nb`

#### Scenario: Objects and categories stay labels
- **WHEN** `dictcc_static` is asked for `stille` and for `løper`
- **THEN** the `å stille` item has `labels:["et spørsmål","a question"]`, and a `løper` item has `sjakk` and `Schach` in `labels` and in no `definition`

#### Scenario: uvanlig is a gloss
- **WHEN** `dictcc_api` is asked for `svær`
- **THEN** an item has `definition.nb` `uvanlig` and `definition.de` `ungewöhnlich`, and no `labels` list contains `uvanlig`

#### Scenario: A four-word gloss
- **WHEN** `dictcc_api` is asked for `et syn`
- **THEN** an item has `definition.nb` `evne til å se` and `definition.de` containing `Sehkraft`, and no `labels` list contains `evne til å se`
