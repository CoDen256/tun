# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
