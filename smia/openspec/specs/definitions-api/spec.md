# definitions-api Specification

## Purpose

`POST /definitions` looks up a Norwegian word or phrase in a dictionary-type provider (dict.cc, LEXIN, Google's dictionary surface) and returns its equivalents or definitions as flat candidates, following the `lookup-cache` and `candidate-contract` conventions. Split out of `/translations`, which keeps only the machine-translation engines.

## Requirements

### Requirement: Dictionary lookup is its own kind
*(Amended by senses-and-expressions SE14: `lang` replaces `lang_from`/`lang_to`.)*

The system SHALL expose `POST /definitions` accepting `{query, lang?, provider, pos?, limit?}` and returning `{provider, headword, candidates}`, plus `GET /definitions/{id}` returning the same payload for a recorded lookup. It SHALL be registered as a kind and SHALL use the shared lookup cache keyed on `(kind, provider, sha256(input))`.

`lang` SHALL be the language of `query` and SHALL default to `nb`. There is no target-language field: a provider SHALL return every target language it holds for that source, each as a key of an item's `definition`. A provider that does not support the given `lang` SHALL reject it as an unsupported language (a 4xx caller error). A request carrying `lang_from` or `lang_to` SHALL be rejected with a 400 that names the field as retired, so that a caller on the old contract fails loudly.

`headword` SHALL be `query` with a leading `å ` and a leading `en`/`ei`/`et` removed, as `parse_query` computes it, and SHALL be present on every response including an empty one. Key order `provider`, `headword`, `candidates` SHALL be re-imposed on every way out. A lookup the provider answers with nothing SHALL return `candidates: []` with HTTP 200, cached as a valid negative result.

#### Scenario: Every target language at once
- **WHEN** `/definitions` is called with `{query:"en fyr", provider:"dictcc_static"}`
- **THEN** the response carries `headword: "fyr"`, and its items include both `definition.en` and `definition.de` values

#### Scenario: Retired fields rejected
- **WHEN** `/definitions` is called with `{query:"fyr", lang_from:"nb", lang_to:"en", provider:"dictcc_static"}`
- **THEN** the response is a 400 naming `lang_from` (or `lang_to`) as retired

#### Scenario: Word absent from the provider
- **WHEN** `/definitions` is called for a word the named provider has no entry for
- **THEN** the response is `{provider, headword, candidates: []}` with HTTP 200

#### Scenario: Unknown provider is named
- **WHEN** `/definitions` is called with `provider: "bing"`
- **THEN** the response is a 400 naming `bing` as not a `definitions` provider, listing the available ones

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

### Requirement: Senses are one bracket carrying labels and the article
*(Superseded by SE2: the article is the candidate's `gender`, and the labels are the item's `labels`.)*

No provider SHALL produce the `[…] {article}` notation on this kind. On `/definitions` register labels are kept, exactly as before; they now live in `labels`.

#### Scenario: Labels and article as fields
- **WHEN** `dictcc_static` is asked for `fyr`
- **THEN** a candidate `{entry:"fyr", pos:"substantiv", gender:"en", …}` holds an item whose `definition` has `en` `guy` and `de` containing `Kerl`, with `labels:["uform.","coll.","ugs."]`, and no value anywhere contains `[`, `]`, `{` or `}` inside `labels` *(amended 2026-12-09: the gloss `mann` is a definition value, Requirement: dict.cc glosses are definition values)*

#### Scenario: Gender alone
- **WHEN** `dictcc_static` is asked for `bok`
- **THEN** a candidate has `gender: "en/ei"` and an item `{definition:{en:"book"}}` with no `labels` key

### Requirement: dict.cc entries merge by part of speech and definition
*(Restated for SE2/SE14.)*

For `provider=dictcc_api` and `provider=dictcc_static`, on `lang: "nb"` both the NO-EN and NO-DE data SHALL be read, and the items SHALL carry `definition.en` or `definition.de` respectively. Each entry SHALL first be one item: its target word, plus the target-side glosses, in its pair's language, and the Norwegian-side glosses in `nb` (Requirement: dict.cc glosses are definition values). When a candidate has exactly one English and exactly one German target word, they SHALL be one item. Items sharing any definition value in the same language (compared case-insensitively) SHALL then merge, transitively, per Requirement: Items sharing a definition value are one item. Items sharing nothing stay separate, because several words of one language are not otherwise aligned across the two pairs. Both providers SHALL support only `lang: "nb"`; any other `lang` SHALL be rejected as an unsupported language. Surviving entries SHALL be grouped into candidates by `(entry, pos, gender)`. Within a candidate, entries with the same target word SHALL be one item, whose `labels` are the union of the contributing entries' labels in first-appearance order. Entries differing in gender SHALL fall into different candidates.

#### Scenario: One word per language merges
- **WHEN** `dictcc_api` is asked for `et fyr`, whose `et` candidate has only `lighthouse` (NO-EN) and `Leuchtturm` (NO-DE)
- **THEN** that candidate's `definitions` is exactly `[{definition:{en:"lighthouse", de:"Leuchtturm"}, labels:["naut."]}]`

#### Scenario: Several words in a language, nothing shared, stay separate
- **WHEN** `dictcc_static` is asked for `stille`
- **THEN** the `adjektiv` candidate holds `quiet`, `silent` and `still` as `en` items and `leise` and `still` as `de` items, five items, none holding two languages

#### Scenario: Glosses chain into one sense
- **WHEN** `dictcc_api` is asked for `en fyr`
- **THEN** the `gender:"en"` candidate's `definitions` is exactly `[{definition:{nb:"mann/ung mann", en:"guy", de:"Typ/Kerl/Bursche"}, labels:["uform.","coll.","ugs."]}, {definition:{nb:"brann", de:"Feuer"}, labels:["også fig.","auch fig."]}, {definition:{nb:"fyrtøy", de:"Feuerzeug"}}]`

#### Scenario: Same word, two genders
- **WHEN** `dictcc_static` is asked for `engelsk`, whose dump rows are `engelsk {m} → English` and `engelsk {n} [ubøy.] → English`
- **THEN** a candidate with `gender: "en"` holds `{definition:{en:"English"}}`, and a candidate with `gender: "et"` holds `{definition:{en:"English"}, labels:["ubøy."]}`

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

### Requirement: lexin answers Norwegian definitions, parentheses ignored in the comparison
*(Amended by SE3/SE9.)*

`provider=lexin` SHALL support only `lang: "nb"` and SHALL fill `definition.nb` only; any other `lang` SHALL be rejected as an unsupported language. An entry SHALL contribute only when its oppslagsord, **with every parenthesised group removed** and then with a leading article or infinitive marker and case removed, equals the request's `headword`. No other partial match SHALL be introduced.

Each LEXIN entry SHALL be one item:
- `definition.nb` is the entry's definition.
- `examples` are its `eks` lines.
- `complement` is the content of a parenthesised group in the oppslagsord.
- `labels` are drawn from three sources: the register note (`kom`, excluding `pol-N`/`hom-N` indices); a leading parenthesised usage note of the definition, which is removed from the definition text (`(om tid:) vare, pågå` → label `om tid`, definition `vare, pågå`); and the grammar note (`grm`).

The candidate's `entry` SHALL be the oppslagsord without that parenthesised group, `pos` SHALL be LEXIN's word class mapped (`verb_no_partisipp` → `verb`), and `gender` SHALL be the article derived from the inflection line.

A grammar note stating the word is also used as another part of speech SHALL remain a label. It SHALL NOT split the entry into a candidate of that part of speech, since LEXIN does not attribute its examples to one or the other.

#### Scenario: Parenthesised complement becomes an item complement
- **WHEN** `lexin` is asked for `å stille opp`, where LEXIN holds `stille opp` and `stille opp (for)`
- **THEN** one candidate has `entry: "stille opp"` with two items, the second `{definition:{nb:"være til hjelp og støtte for noen"}, complement:"for", examples:[{nb:"stille opp for vennene sine"}]}`

#### Scenario: No other partial match
- **WHEN** `lexin` is asked for `å stille opp`
- **THEN** no candidate's `entry` is `stille` or `stille opp noen`

#### Scenario: Grouped by PoS with examples
- **WHEN** `lexin` is asked for `stille`
- **THEN** there are exactly two candidates, `adjektiv` with 2 items and `verb` with 3 items, and the verb item `framføre, rette` has `examples` `[{nb:"stille et spørsmål"},{nb:"stille krav"}]`

#### Scenario: Also-used-as note is a label
- **WHEN** `lexin` is asked for `stille`
- **THEN** the `adjektiv` item `uten bevegelse, helt i ro` has `labels: ["brukes også som adverb"]`, and no candidate has `pos: "adverb"`

#### Scenario: Usage note lifted into labels
- **WHEN** `lexin` is asked for `ta`
- **THEN** an item is `{definition:{nb:"vare, pågå"}, labels:["om tid"], examples:[{nb:"reisen tar 20 minutter"}, …]}`

#### Scenario: Other languages rejected
- **WHEN** `lexin` is asked for `fyr` with `lang: "en"`
- **THEN** the response is the unsupported-language error

#### Scenario: Upstream refusal is a failure
- **WHEN** LEXIN answers a lookup with `{"err": "Access denied", "error_exist": true}`
- **THEN** the lookup fails as a provider error and the result is not cached as an empty answer

#### Scenario: Requests are paced
- **WHEN** two uncached `lexin` lookups arrive within the configured minimum interval
- **THEN** the second request to LEXIN is delayed until the interval has elapsed

### Requirement: google reads its dictionary surface on the call it already makes
*(Amended by SE16: without a target field, google on `lang: nb` answers English and German equivalents and Norwegian synonyms together.)*

`provider=google` SHALL support `lang: "nb"`. It SHALL issue exactly two `translate_a/single` requests, with targets `en` and `de`, each carrying `dt=bd` and `dt=ss` and `hl` set to the source language. No new host or credential SHALL be introduced.

Candidates SHALL be grouped by `(entry, pos)` per SE2. `entry` is the group's `base_form`, and `pos` is the group's label passed through the canonical PoS vocabulary; an unrecognised label SHALL yield no `pos`.
- Each `dict[].entry[]` word SHALL be one item, `{definition:{<target>: word}, labels:["← " + reverse translations joined " / "]}`, ordered by `score` descending within its group.
- Each `synsets[].entry` group, from either response and deduplicated, SHALL be one item `{definition:{nb: synonyms deduplicated, joined " / "}, labels:["synonym"]}`.

Within a candidate, items SHALL be ordered `nb`, then `en`, then `de`. google SHALL carry no `gender` and no `examples`. No `synonyms` field SHALL exist.

#### Scenario: Three languages from two calls
- **WHEN** `google` is asked for `lys`
- **THEN** a `substantiv` candidate holds `{definition:{nb:"stearinlys"}, labels:["synonym"]}`, then `{definition:{en:"candle"}, labels:["← lys"]}`, and at least one item with a `definition.de`

#### Scenario: Part of speech is canonical
- **WHEN** `google` is asked for `rett`
- **THEN** candidates carry `pos` values from `substantiv`, `adjektiv` and `adverb`, and no candidate carries a `pos` outside the canonical vocabulary

#### Scenario: No dictionary entry
- **WHEN** `google` is asked for a word for which neither response holds `dict[]` or `synsets[]`
- **THEN** the response has `candidates: []` with HTTP 200

### Requirement: The part-of-speech hint orders definitions and never filters
`/definitions` SHALL accept `pos` holding one of the canonical values. When given, candidates whose `pos` equals it SHALL sort before all others. When it is absent, the part of speech asserted by the query's own text SHALL be used in its place (`å stille` asserts `verb`). No candidate SHALL ever be omitted on account of part of speech, and no `gender` request field SHALL be accepted: the gender hint is the article inside `query`.

`/definitions` SHALL accept an optional `limit`, a positive integer, which caps the number of candidates returned after ordering. When it is absent, every candidate is returned.

Ordering and `limit` SHALL be applied **after** the cache read, so changing only `pos` or `limit` never causes a new provider call and is never part of a request's cache identity.

Order, major key first:
1. The `pos` hint.
2. A candidate whose `gender` matches the article in `query` (`en` matches `en` and `en/ei`; `ei` matches `ei` and `en/ei`; `et` matches `et`).
3. The provider's own order.

#### Scenario: Hint moves matching candidates first
- **WHEN** `dictcc_static` is asked for `stille` with `pos: "verb"`
- **THEN** the first candidate has `pos: "verb"` and the `adjektiv` candidates are still present after it

#### Scenario: No hint, no filtering
- **WHEN** the same lookup is made without `pos`
- **THEN** the response holds the same set of candidates, in the provider's own order

#### Scenario: The text's own signal is read
- **WHEN** `dictcc_static` is asked for `å stille` with no `pos` field
- **THEN** the first candidate has `pos: "verb"`

#### Scenario: Article orders the genders
- **WHEN** `dictcc_static` is asked for `et fyr`
- **THEN** the first candidate has `gender: "et"`, and its items include `{definition:{en:"lighthouse"}, …}`

#### Scenario: Limit caps candidates
- **WHEN** `ordbokene` is asked for `stille` with `limit: 1`
- **THEN** exactly one candidate is returned, and the same call with `limit: 1` and `pos: "adjektiv"` returns the `adjektiv` candidate

### Requirement: Candidates of one part of speech are contiguous
Every `/definitions` response SHALL order candidates so that all candidates sharing the same `pos` (absent equals absent) are adjacent. No candidate SHALL carry a `best` or `pick` field.

#### Scenario: Leading block without a hint
- **WHEN** `dictcc_static` is asked for `rett` without `pos`
- **THEN** the candidates sharing a `pos` are adjacent, and no candidate has a `pick` or `best` key

### Requirement: Citation-form input resolves against the dictionary providers
`POST /definitions` SHALL resolve Norwegian text supplied in citation form — an indefinite article plus noun (`en kalv`, `ei bok`, `et hus`) or the infinitive marker plus verb (`å komme`) — against `dictcc_api`, `dictcc_static` and `lexin`, applying the `norwegian-input` capability's query-variant rules. The article stripped from a noun query SHALL NOT be discarded: it is the gender hint used for ordering.

#### Scenario: Article and infinitive marker
- **WHEN** `dictcc_api` is asked for `å rense`
- **THEN** a `verb` candidate with items `to clean` and `to purify` is returned, and no `to clean up` item

### Requirement: ordbokene answers Norwegian definitions on nb→nb only
*(Amended by SE14: the pair becomes `lang: "nb"`, which fills `definition.nb` only.)*

`provider=ordbokene` SHALL support only `lang: "nb"` and SHALL fill `definition.nb` only; any other `lang` SHALL be rejected as an unsupported language. The nynorsk dictionary SHALL NOT be reached.

It SHALL answer from ordbokene's article API: a search for the headword, followed by one article fetch per returned article id. An article SHALL contribute only when its lemma, with any parenthesised group removed and then with a leading article or infinitive marker and case removed, **equals** `headword`. Every homograph article of the matching lemma SHALL contribute. A `sub_article` SHALL contribute nothing on this kind.

#### Scenario: Norwegian only
- **WHEN** `ordbokene` is asked for `fyr`
- **THEN** every item's `definition` has the single key `nb`

#### Scenario: Other languages rejected
- **WHEN** `ordbokene` is asked for `fyr` with `lang: "en"`
- **THEN** the response is the unsupported-language error

#### Scenario: Inflection-resolved lemmas are dropped
- **WHEN** `ordbokene` is asked for `fyr`, for which ordbokene also returns the article for `fyre`
- **THEN** no candidate's `entry` is `fyre`

#### Scenario: Inflected query finds nothing
- **WHEN** `ordbokene` is asked for `stilte`
- **THEN** the response is `{provider:"ordbokene", headword:"stilte", candidates: []}` with HTTP 200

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

### Requirement: ordbokene labels and the article come from its published data
*(Amended by SE2/SE7.)*

For `provider=ordbokene`, the candidate's `gender` SHALL be derived from the lemma's paradigm tags:
- masculine → `en`
- feminine → `ei`
- neuter → `et`
- feminine and masculine → `en/ei`

A non-noun SHALL carry no `gender`.

An item label SHALL be the leading `… :` prefix of an explanation, read after placeholder resolution, written without the colon in ordbokene's wording with abbreviations expanded from its concepts table. It SHALL be removed from `definition.nb`. An abbreviation outside such a prefix SHALL stay inline.

#### Scenario: Gender from the paradigm
- **WHEN** `ordbokene` is asked for `fyr`
- **THEN** a candidate with `gender: "en"` holds the item `mann, kar`, and a candidate with `gender: "et"` holds the lighthouse item

#### Scenario: Label and gender as fields
- **WHEN** `ordbokene` is asked for `stille`
- **THEN** a `substantiv` candidate with `gender: "et"` holds `{definition:{nb:"måte å stemme en fele på"}, labels:["i norsk folkemusikk"], examples:[{nb:"slåtten går på et spesielt stille"}]}`

#### Scenario: The ordering layer is unchanged
- **WHEN** `ordbokene` is asked for `et fyr`
- **THEN** the first candidate has `gender: "et"`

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

### Requirement: kaikki answers English definitions with aligned examples
`provider=kaikki` SHALL support only `lang: "nb"` and SHALL fill `definition.en` only; any other `lang` SHALL be rejected as an unsupported language. Only entries whose word equals `headword` SHALL contribute.

Each sense SHALL be one item:
- `definition.en` is its gloss(es), joined by `; `.
- `examples` are its examples of type `example`, as `{nb, en}` using the dump's own translation. Quotations are excluded.
- `labels` are its usage, register and topic tags, excluding gender tags and inflection-only tags such as `indeclinable`.

The candidate's `gender` SHALL come from the gender tags. A sense tagged `form-of` or `alt-of` SHALL NOT be an item, and an entry with no remaining item SHALL yield no candidate. Entries sharing word, PoS and gender SHALL merge into one candidate in dump order. No example from another entry SHALL ever appear.

#### Scenario: Aligned example
- **WHEN** `kaikki` is asked for `rett`
- **THEN** the `substantiv` candidate has `gender: "en"` and holds `{definition:{en:"dish, course (part of a meal)"}, examples:[{nb:"tre retters middag", en:"three-course meal"}]}`

#### Scenario: Form-of entries are not senses
- **WHEN** `kaikki` is asked for `rett`
- **THEN** no candidate has `pos: "verb"`, and no `definition.en` contains `imperative of`

#### Scenario: Etymologies merge and labels are kept
- **WHEN** `kaikki` is asked for `stille`
- **THEN** exactly one `verb` candidate holds `to set`, `to ask (a question)` and `{definition:{en:"to calm; to still"}, labels:["transitive","archaic","medicine"], examples:[{nb:"han stillet det blødende såret", en:"he stilled the bleeding wound"}]}`, and no `labels` contains `indeclinable` or `masculine`

#### Scenario: No foreign examples
- **WHEN** `kaikki` is asked for `rett`
- **THEN** no example's `nb` is `Kunden har alltid rett.` or contains `satte politiet på rett spor`

#### Scenario: Other languages rejected
- **WHEN** `kaikki` is asked for `rett` with `lang: "de"`
- **THEN** the response is the unsupported-language error

### Requirement: dict.cc glosses are definition values
A dict.cc `[…]` bracket that is not a register label SHALL be classified as a **gloss** (another word for the entry) or **context**. A gloss SHALL be a definition value: on the Norwegian side in `definition.nb`, on the target side in that pair's language, split on commas. Context SHALL stay in `labels`. This applies to `/definitions` and `/expressions` alike.

A bracket SHALL be a gloss only when every comma-separated part is one or more words of letters (no word limit) (an inner hyphen or apostrophe allowed) with no dot, digit, `+`, `{`, `:` or parenthesis; the first word is not an article, pronoun, preposition or adverb such as `et`, `noen`, `for`, `a`, `sth`, `jdn`, `auch`; no word is capitalised on the Norwegian and English sides; no capitalised word is followed by a lower-case one on the German side; and the part is not a known context or category word (`stjernebilde`, `sjakk`, `Schach`, `food`, `veraltend`, …). The lists are the builder's and may be extended; a wrong classification moves a word between `labels` and `definition`, and never drops it.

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

#### Scenario: A long explanation is a gloss
- **WHEN** a dict.cc row's Norwegian side carries the bracket `[person som leder husholdningen ved et hoff eller i et herskapelig hus]`
- **THEN** that text is the item's `definition.nb` and not a label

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
For `provider=dictcc_api` and `provider=dictcc_static`, an entry whose cleaned source term is `headword` followed by a complement tail SHALL contribute to `headword`'s candidates as an item with `complement` = that tail as dict.cc writes it. A complement tail is `OBJ` or `P OBJ`, optionally followed by one parenthesised group (`noe (med noen)`). `OBJ` is one of `noe`, `noen`, `noe/noen`, `noen/noe`. `P` is one word from a closed list of **prepositions** (the builder's, extendable); any other word, an adverb or particle, makes the tail not a complement. No other tail SHALL qualify.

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

#### Scenario: Parenthesised extension
- **WHEN** `dictcc_static` is asked for `ta opp`
- **THEN** one item carries `complement: "noe"` with `definition.de` `etw. aufnehmen`, and another carries `complement: "noe (med noen)"` with `definition.nb` `bringe frem noe til drøfting` and `definition.de` `etw. (jdm. gegenüber) ansprechen/thematisieren`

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

### Requirement: German case labels are dropped
For `provider=dictcc_api` and `provider=dictcc_static`, on every kind, a label consisting only of grammatical-case markers (`Nom.`, `Akk.`, `Dat.`, `Gen.`, optionally `+`-prefixed) joined by connecting words and punctuation (`auch`, `oder`, `od.`, `meist`, `selten`, `ugs.`, `veraltet`, `pl.`, `im Pl. mit`, `,`, `;`, `/`) SHALL be dropped. A label with any other content is kept whole.

#### Scenario: Akk. dropped
- **WHEN** `dictcc_api` is asked for `stille opp`
- **THEN** the `etw. aufstellen` item has no `labels` containing `Akk.`

#### Scenario: Combinations dropped
- **WHEN** a dict.cc row carries `[Gen., ugs. auch Dat.]`
- **THEN** no label is emitted for it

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
