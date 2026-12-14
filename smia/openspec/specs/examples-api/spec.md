## Purpose

`POST /examples` looks up Norwegian example sentences/phrases for a word, following the `lookup-cache` contract. Fills stabbur's note-editor `context_text`/X-field gap: a short, ranked list of candidates showing a word used in context, with no translation (that's `/translations`' concern). Backed by two dictionary providers (`ordbokene`, `kaikki` — examples filed under a lemma, returned in source order) and two corpus providers (`tatoeba`, `leipzig` — naturally-occurring sentences found via inflected-form expansion and ranked for length/completeness).

## Requirements

### Requirement: Example lookup returns a short ranked candidate list
`POST /examples` SHALL accept `{query, lang, provider, limit?, pos?}` (`lang` defaults to `nb`; only Norwegian Bokmål is supported; `pos` per the `candidate-contract` hint) and return `{provider, candidates: [{example, type, translations?, pos?, sense?, source?, expression_examples?, audio?}]}`, following the `lookup-cache` contract and calling only the named provider.

Each candidate's `example` SHALL be Norwegian example text from the source, **normalised as a sentence** as described in "Example text is returned as a well-formed sentence". No candidate SHALL carry a field named `text`.

Every candidate SHALL carry `type`, one of `expression` (a fixed expression or idiom; `example` is the expression itself and `sense` its meaning), `example` (a short lexicographer's example, including the word used as another part of speech, which then carries that `pos`), `quotation` (a citation from literature or press) or `sentence` (a sentence found in a text corpus). Candidates SHALL NOT carry `best` (see `candidate-contract`).

`translations`, `pos`, `sense`, `type`, `expression_examples` and `audio` are **display-only** metadata: `translations` is an object keyed by language (`en`, `de`) holding the source's own translation(s) of the example where it has them, several same-sense texts in one language joined with `/`, a language the source lacks omitted; `audio: true` marks an expression of which the provider holds a human Norwegian recording, fetchable through `/tts` with the same provider and the candidate's `example` as the `query` — which resolves, because `/tts`'s exact-headword rule strips the same annotation groups `example` already has removed; `pos` follows `candidate-contract` (always a list); `sense` is the meaning the example illustrates where the provider attaches examples to a definition, and SHALL contain no unresolved placeholder character; `expression_examples` lists, on an `expression` candidate, that expression's own examples. `source` SHALL name the sub-source a candidate came from. Every optional field SHALL be omitted by a provider that has nothing meaningful to report, rather than filled with a placeholder.

`limit` SHALL default to 3 and SHALL be clamped to the range 1–10. It bounds the number of candidates whose `type` is not `expression`; `expression` candidates SHALL be returned in full, up to 10 per response, in addition to them. It is part of the request's identifying input, so requests differing only in `limit` are distinct cache resources.

A provider with no examples for the requested text SHALL return `{provider, candidates: []}` rather than an error.

#### Scenario: A word with examples
- **WHEN** `POST /examples` is called with `{query: "kalv", lang: "nb"}` and a provider that has examples for it
- **THEN** the response contains at most 3 candidates, each with Norwegian `example` and no `text` field

#### Scenario: Every candidate is typed
- **WHEN** any provider returns candidates
- **THEN** each carries `type` with one of `expression`, `example`, `quotation`, `sentence`, and none carries `best`

#### Scenario: Candidates carry no translation
- **WHEN** a provider's source holds no translation of an example
- **THEN** the candidate has no `translations` field, and no candidate carries a field named `translation` (superseded rule: a translation the source does hold is now passed through, see next scenario)

#### Scenario: Source translation is passed through
- **WHEN** a provider's source holds an English translation of an example
- **THEN** the candidate carries it as `translations.en`

#### Scenario: Explicit limit
- **WHEN** `POST /examples` is called with `limit: 10`
- **THEN** at most 10 non-expression candidates are returned, plus at most 10 expressions

#### Scenario: Expressions do not consume the limit
- **WHEN** `provider=ordbokene` is called for `stille` with `limit: 3`
- **THEN** every expression (at most 10) and up to 3 other candidates are returned

#### Scenario: Limit is clamped
- **WHEN** `POST /examples` is called with a `limit` below 1 or above 10
- **THEN** the effective limit is clamped into the 1–10 range rather than rejected

#### Scenario: Limit participates in cache identity
- **WHEN** the same text is requested with `limit: 3` and then with `limit: 10` for the same provider
- **THEN** the two resolve to different resource ids, each retrievable via `GET /examples/{id}` and each returning the payload that its own `POST` returned

#### Scenario: No examples found
- **WHEN** the named provider has no examples for the requested text
- **THEN** the response is `{provider, candidates: []}` and the request succeeds

#### Scenario: Unsupported language
- **WHEN** `POST /examples` is called with a `lang` other than `nb`
- **THEN** the request is rejected with a client error rather than silently answered from Norwegian data

### Requirement: Provider set spans dictionary and corpus sources
`/examples` SHALL be backed by four providers of two distinct kinds:

- **Dictionary providers**, returning examples a lexicographer filed under the lemma: `ordbokene` (a live call against the ordbokene.no article API, reading `example` nodes from each definition) and `kaikki` (the local kaikki.org dump's `senses[].examples[]`).
- **Corpus providers**, returning naturally-occurring sentences that contain the lemma: `tatoeba` (a local import of Tatoeba's Norwegian Bokmål sentence export) and `leipzig` (a local import of the Leipzig Corpora Collection's Norwegian Bokmål corpora).

Because more than one provider is configured, `provider` is a required request field per the `lookup-cache` contract.

No provider SHALL generate example text. Every candidate SHALL be text that exists in the provider's source, consistent with this service's standing rule that providers look things up rather than synthesize.

#### Scenario: Dictionary provider attaches a sense
- **WHEN** `provider=ordbokene` is used for a word whose article has examples under more than one definition
- **THEN** each candidate carries the `sense` of the definition it illustrates

#### Scenario: Corpus provider reports its corpus
- **WHEN** `provider=leipzig` is used
- **THEN** each candidate's `source` names which of that provider's corpora the sentence came from

#### Scenario: No generated examples
- **WHEN** no configured provider has an example for the requested text
- **THEN** the system returns an empty candidate list rather than composing a sentence

### Requirement: The leipzig provider is one provider spanning several corpora
`leipzig` SHALL be a single provider whose data spans its several constituent corpora, returning one candidate per selected sentence tagged with that sentence's `source`, rather than being registered as one provider name per corpus. A single `leipzig` lookup SHALL consider all of its corpora and rank across them together.

This mirrors how a multi-dialect pronunciation provider is registered once and distinguishes its data by a per-candidate tag, rather than as several provider names.

#### Scenario: One provider name
- **WHEN** `GET /providers` is called
- **THEN** `examples` lists `leipzig` once, not one entry per constituent corpus

#### Scenario: Ranking spans corpora
- **WHEN** `provider=leipzig` is used for a word present in more than one of its corpora
- **THEN** the returned candidates may come from different corpora, selected by rank rather than by corpus precedence

### Requirement: Corpus providers match any inflected form of the queried word
A corpus provider SHALL return sentences containing **any** inflected surface form of the queried word, not only the form as typed. Form expansion SHALL be driven by the service's imported Norwegian inflection table, which is authoritative for Norwegian morphology including irregular forms.

The corpus text index SHALL NOT be built with a stemming or stopword-filtering text-search configuration. Both are disqualifying for this capability, as verified against the target database:

- A Norwegian stemmer fails to relate umlaut plurals to their lemma (`bok`/`bøker`, `mann`/`menn`, `hånd`/`hender`, `fot`/`føtter`), so those forms would never be found.
- The Norwegian stopword list removes high-frequency verb forms including `kom`, `var`, `ble`, `hadde` and `er` from the index entirely, which would make it impossible to ever return an example sentence for `komme`, `være`, `bli` or `ha` via its preterite — among the most important words a learner needs.

A word absent from the inflection table SHALL be searched by its surface form alone, returning a narrower result rather than an error.

#### Scenario: Regular inflected forms are matched
- **WHEN** `provider=leipzig` is used with `{text: "kalv"}`
- **THEN** sentences containing `kalven`, `kalver` and `kalvene` are eligible candidates, not only those containing `kalv`

#### Scenario: Irregular plural is matched
- **WHEN** a corpus provider is used with `{text: "bok"}`
- **THEN** sentences containing `bøker` are eligible candidates

#### Scenario: A stopword-listed preterite is matched
- **WHEN** a corpus provider is used with `{text: "komme"}`
- **THEN** sentences containing `kom` are eligible candidates

#### Scenario: An unrelated word is not matched
- **WHEN** a corpus provider is used with `{text: "kalv"}`
- **THEN** a sentence containing only an unrelated similar word (e.g. `kalkun`) is not a candidate

#### Scenario: A word outside the inflection table still answers
- **WHEN** a corpus provider is used with a word the inflection table does not list (e.g. a proper noun or recent loanword)
- **THEN** the lookup matches that surface form alone and returns whatever it finds, rather than failing

### Requirement: Corpus candidates are ranked, and ties are broken without positional bias
Because a corpus query can match tens of thousands of sentences while at most ten are returned, a corpus provider SHALL rank its matches and return the highest-ranked. The ranking SHALL prefer, in descending order of influence:

1. Sentences of a card-usable length, strongly preferring short ones.
2. Sentences that appear syntactically complete — beginning with a capital letter and ending in sentence-final punctuation.
3. Sentences with few capitalised words after the first, which indicate source-specific named entities.
4. Sentences with few or no digits.

A corpus provider SHALL exclude outright any matched sentence that contains a URL, or that contains an internal sentence boundary indicating the line holds more than one sentence.

Ties in rank SHALL be broken deterministically but **without positional bias** — specifically not by source row order. The corpora are approximately alphabetically ordered, so breaking ties by row order produces candidate sets whose sentences all begin with the same letter. Tie-breaking SHALL be a deterministic function of the sentence and the query, so that a repeated request yields the same candidates while exhibiting no alphabetical skew.

Dictionary providers SHALL NOT apply this ranking: they order by type, part of speech and form tiers, and keep source order within a tier; those examples were selected by a lexicographer and reordering them by length would degrade them.

#### Scenario: Short complete sentences outrank long ones
- **WHEN** a corpus provider matches both a short complete sentence and a long one for the same word
- **THEN** the short one is ranked higher

#### Scenario: Embedded metadata is ranked down
- **WHEN** a matched sentence begins with embedded source metadata such as a date and timestamp
- **THEN** its digit content ranks it below a comparable sentence without digits

#### Scenario: Multi-sentence lines are excluded
- **WHEN** a matched corpus line contains two sentences joined together
- **THEN** it is not returned as a candidate

#### Scenario: URLs are excluded
- **WHEN** a matched corpus line contains a URL
- **THEN** it is not returned as a candidate

#### Scenario: No alphabetical bias in tie-breaking
- **WHEN** a corpus query produces many matches of equal rank
- **THEN** the returned candidates are not all sentences beginning with the same letter

#### Scenario: Ranking is reproducible
- **WHEN** the same query is made twice against the same corpus data
- **THEN** the same candidates are returned in the same order

#### Scenario: Dictionary providers preserve source order
- **WHEN** `provider=ordbokene` or `provider=kaikki` returns several examples within one ranking tier
- **THEN** they appear in the order the source lists them, not reordered by length

### Requirement: Dictionary providers resolve source-specific example encodings
`ordbokene` SHALL walk an article's definitions recursively, since example nodes nest inside definition elements, and SHALL resolve the placeholder markers the API uses inside example quotes by substituting the quote's own usage items in order. An example whose placeholder count does not match its available substitutions SHALL be skipped rather than returned with an unresolved placeholder.

A placeholder item that names one of ordbokene's own abbreviations SHALL be expanded using the expansion published by ordbokene's concepts table, not a locally maintained list — a locally maintained list covering only part of the vocabulary emits raw identifiers for the rest. An identifier absent from the fetched table, or a fetch that fails, SHALL fall back to the identifier itself: a visible gap, never a guess, and never a failed lookup.

`kaikki` SHALL exclude examples that are morphology or derivation illustrations rather than usage examples (text containing `→` or ` + `, or a single token), and SHALL repair or exclude defective source records:

- an example with no translation whose `ref` is not a citation (does not start with a year) and ends in a parenthesised source SHALL be returned with `example` = that `ref` without the parenthesised source, and `translation` = the source's `text`;
- an example with no translation whose text contains ` — ` SHALL be split: the left side is `example`, the right side `translation`;
- an example whose text contains `http` or `→ISBN` SHALL be excluded;
- after the above, an example whose unambiguous English function words outnumber its Norwegian ones SHALL be excluded.

#### Scenario: Placeholder resolution
- **WHEN** `provider=ordbokene` returns an example whose quote contains a placeholder marker and a corresponding usage item
- **THEN** the candidate's `example` has the placeholder replaced by that item, with no marker character remaining

#### Scenario: Abbreviations are expanded, not emitted raw
- **WHEN** an ordbokene sense resolves an abbreviation such as the one for `til forskjell fra` or `eller lignende`
- **THEN** the sense text carries that expansion, and no candidate's `sense` contains a raw identifier such as `t_forsk_f` or `e_l`

#### Scenario: Unknown abbreviation degrades visibly
- **WHEN** an ordbokene item names an abbreviation absent from the concepts table, or the concepts table could not be fetched
- **THEN** the identifier itself appears and the lookup still returns its candidates

#### Scenario: Example without a placeholder
- **WHEN** an ordbokene example quote contains no placeholder
- **THEN** its text is returned verbatim

#### Scenario: Unresolvable placeholder is skipped
- **WHEN** an ordbokene example's placeholder count does not match its usage items
- **THEN** that example is omitted rather than returned with a literal marker

#### Scenario: Nested examples are found
- **WHEN** an ordbokene article nests examples inside sub-definitions
- **THEN** those examples are found rather than missed by a shallow scan

#### Scenario: kaikki morphology fragments are excluded
- **WHEN** a kaikki entry's examples include a derivation illustration rather than a sentence
- **THEN** it is not returned as a candidate

#### Scenario: kaikki translations are discarded
- **WHEN** a kaikki example carries a translation field
- **THEN** the candidate's `example` contains only the Norwegian text, and the translation is carried separately as display-only `translations.en` (it is no longer dropped from the candidate — smia-provider-unification E2)

#### Scenario: kaikki swapped fields are repaired
- **WHEN** `provider=kaikki` is used for `buss`
- **THEN** a candidate has `example` `Jeg gråter heller i en Mercedes enn på bussen, for å si det sånn.` and `translations.en` starting `I'd rather cry in a Mercedes`, and no candidate's `example` is English

#### Scenario: kaikki inline translation is split
- **WHEN** `provider=kaikki` is used for `kamel`
- **THEN** a candidate has `example` `Enpuklet kamel.` and `translations.en` `dromedary`

#### Scenario: kaikki citations are excluded
- **WHEN** `provider=kaikki` is used for any word
- **THEN** no candidate's `example` contains `http` or `ISBN`

### Requirement: lexin examples provider
`/examples` SHALL be backed additionally by `lexin`, a dictionary provider: a live call against LEXIN's findwords API (lexin.oslomet.no). Only entries whose headword — with `~` removed and parenthesised parts dropped — equals the queried word, or that list the queried word among their inflected forms, SHALL contribute; entries LEXIN returns because their headword merely contains the query (phrasal verbs, compounds) SHALL be left out. Each example SHALL be a candidate `{example, type: "example", sense?, pos?}`, `sense` being that entry's definition. Each idiom SHALL be a candidate with `type: "expression"`, `example` = the idiom without its final parenthesised meaning, and `sense` = that meaning. No candidate SHALL carry `translations`. Only `lang=nb` is supported; any other `lang` SHALL return no candidates.

A lookup LEXIN refuses (an error body in an otherwise successful HTTP response) SHALL be a provider failure, never an empty `candidates` array.

#### Scenario: Examples carry the entry's definition as sense
- **WHEN** `provider=lexin` is used for `avlyse`
- **THEN** a candidate has `example` `Konserten ble avlyst.` and `sense` `innstille, stanse, stoppe, skrinlegge`

#### Scenario: Source order is preserved
- **WHEN** `provider=lexin` returns examples from several entries
- **THEN** within each ranking tier the candidates appear in LEXIN's response order

#### Scenario: Upstream refusal is a failure
- **WHEN** LEXIN answers with `{"err": "Access denied", "error_exist": true}`
- **THEN** the lookup fails as a provider error and is not cached as an empty answer

#### Scenario: Phrasal verbs and compounds are left out
- **WHEN** `provider=lexin` is used for `stille` with `limit: 10`
- **THEN** no candidate comes from the `stille opp`, `stille inn`, `stille ut` or `fram~stille` entries — e.g. none is `Stille ut malerier.` or `Framstille en atombombe.`

#### Scenario: Idiom becomes an expression
- **WHEN** `provider=lexin` is used for `stille` with `limit: 10`
- **THEN** a candidate has `type: "expression"`, `example` `Holde stille om noe.` and `sense` `ikke avsløre noe`

#### Scenario: Entry PoS is carried
- **WHEN** `provider=lexin` is used for `stille` with `pos: "verb"` and `limit: 10`
- **THEN** `Stille krav.` is a candidate with `pos: "verb"`

#### Scenario: Expressions first, then examples by tier
- **WHEN** `provider=lexin` is used for `stille` with `pos: "adjektiv"` and `limit: 10`
- **THEN** no `type: "example"` candidate precedes a `type: "expression"` candidate, and among examples every `pos: "adjektiv"` candidate precedes every other `pos`

### Requirement: Example text is returned as a well-formed sentence
Every candidate `text` returned by `POST /examples` and by `GET /examples/{id}` SHALL:

- have outer whitespace trimmed;
- start with an upper-case letter: the first letter, after any leading quotes, dashes, brackets or spaces, is upper-cased (including `æ ø å`), and every other character is unchanged;
- end in terminal punctuation: when the text, ignoring trailing closing quotes or brackets, does not already end in `.`, `!`, `?` or `…`, a `.` is added.

Normalisation SHALL be applied to the response after any lookup-cache read, so that cached payloads are returned normalised without being rewritten, and the cache SHALL continue to store the provider's own text.

Within one response, a candidate whose normalised text equals an earlier candidate's SHALL be omitted. An empty text after trimming SHALL be omitted.

#### Scenario: A lower-case fragment
- **WHEN** a provider's candidate text is `komme seg opp`
- **THEN** the returned text is `Komme seg opp.`

#### Scenario: Already a sentence
- **WHEN** a provider's candidate text is `Kommer du i morgen?`
- **THEN** the returned text is `Kommer du i morgen?`, unchanged

#### Scenario: Leading quote and Norwegian letter
- **WHEN** a provider's candidate text is `«øya ligger langt ute»`
- **THEN** the returned text starts with `«Øya` and ends with a full stop next to the closing quote

#### Scenario: A cached raw payload
- **GIVEN** a `/examples` payload cached before this change, with a lower-case candidate that has no final punctuation
- **WHEN** the same request is made again and answered from the cache
- **THEN** that candidate comes back capitalised and ending in `.`

#### Scenario: Duplicates after normalisation
- **WHEN** a provider returns `komme seg` and `Komme seg.` in the same answer
- **THEN** the response carries one candidate `Komme seg.`

### Requirement: kaikki searches its own lists and its full example text
`kaikki` SHALL return (a) the examples kaikki files under the entries of the queried word's lemma(s) — the query resolved through Ordbank's lemma grouping and kaikki's own inflected forms — and (b) any other kaikki example whose text contains any Ordbank form of the queried word. An example found by both SHALL appear once, as (a). Examples from (a) SHALL carry the entry's `pos` (per `candidate-contract`), the sense's English gloss(es) as `sense`, kaikki's English as `translations.en`, and kaikki's `type`; examples from (b) SHALL carry no `pos` and no `sense`.

#### Scenario: Inflected query reaches the lemma's examples
- **WHEN** `provider=kaikki` is used for `mannen`
- **THEN** candidates are returned, including examples kaikki files under `mann`

#### Scenario: Full-text hit from another entry
- **WHEN** a word occurs inside an example kaikki files under a different headword
- **THEN** that example is returned for the word, without `pos`

### Requirement: kaikki ranks by part of speech, form and example type
`kaikki` SHALL order candidates, when a `pos` hint is given, as: (1) own-list, matching PoS, containing the exact queried form; (2) own-list, matching PoS, other form; (3) full-text, exact form; (4) full-text, other form; (5) own-list, different PoS, exact form; (6) own-list, different PoS, other form; then (7) every `type: quotation`, ordered among themselves by the same tiers 1–6. An own-list entry whose mapped PoS does not contain the hint counts as a different PoS; an entry whose source class the canonical vocabulary has no value for carries no `pos` and likewise counts as a different PoS. Without a hint, the order SHALL be own-list exact form, own-list other form, full-text exact form, full-text other form, then quotations. Within a tier, source order SHALL be kept. "Exact form" means the example contains the queried surface form as a whole word, case-insensitively, after a leading `å` or article is stripped. kaikki candidates carry `type: quotation` for the source's quotations and `type: example` for every other example, including untyped ones.

#### Scenario: Matching PoS first
- **WHEN** `provider=kaikki` is used for `få` with `pos: "adjektiv"` and `limit: 10`
- **THEN** every candidate with `pos: "adjektiv"` precedes every candidate with `pos: "verb"`

#### Scenario: Quotations last
- **WHEN** `provider=kaikki` is used for `sol` with `limit: 10`
- **THEN** no candidate with `type: "quotation"` precedes a candidate whose `type` is `example` or absent

#### Scenario: Hint never filters
- **WHEN** `provider=kaikki` is used for `få` with `limit: 10`, once with `pos: "adjektiv"` and once with `pos: "verb"`
- **THEN** both responses contain the same set of `example` values

### Requirement: ordbokene carries part of speech, resolved senses and fixed expressions
`ordbokene` SHALL attribute each candidate the canonical `pos` of the article it comes from (`VERB` verb, `NOUN` substantiv, `ADJ` adjektiv, `ADV` adverb, `PREP` preposisjon, `CCONJ`/`SCONJ` konjunksjon; otherwise no `pos`). A candidate's `sense` SHALL be all explanations of its definition joined with `; `, with every placeholder resolved — a reference to another article by that article's lemma, an abbreviation entity by its expansion — and whitespace collapsed; an explanation that cannot be resolved SHALL be left out of `sense` rather than emitted as a placeholder.

An explanation that marks the word as used as another part of speech (`brukt som adverb:`, `brukt som substantiv:`, `brukt som adjektiv:`, or the same with the part of speech given as an abbreviation entity) SHALL NOT appear in `sense`; the examples under it SHALL carry that part of speech as `pos` and `type: example`. Other notes ending in a colon SHALL be kept in `sense` without the colon.

Each fixed expression the article lists (sub-article), at any depth, SHALL yield exactly one candidate with `type: expression`, `example` = the expression, `sense` = its explanations, `pos` = the parent article's, and `expression_examples` = the expression's own examples (possibly empty); those examples SHALL NOT be returned as separate candidates.

#### Scenario: PoS from the article
- **WHEN** `provider=ordbokene` is used for `stille` with `limit: 10` and `pos: "adjektiv"`
- **THEN** candidates from the ADJ article carry `pos: "adjektiv"` and candidates from the VERB articles carry `pos: "verb"`

#### Scenario: Linked lemma resolved in sense
- **WHEN** `provider=ordbokene` is used for `stille` with `pos: "verb"` and `limit: 10`
- **THEN** the candidate `Tablettene stilte de verste smertene.` has `sense` `stanse, stagge`, and no candidate's `sense` contains `$`

#### Scenario: Used-as-adverb examples
- **WHEN** `provider=ordbokene` is used for `stille` with `pos: "adverb"` and `limit: 10`
- **THEN** `Jeg prøvde å gå stille i trappa.` is a candidate with `pos: "adverb"` and `type: "example"`, and no candidate's `sense` contains `brukt som`

#### Scenario: Fixed expression as a candidate
- **WHEN** `provider=ordbokene` is used for `stille` with `limit: 10`
- **THEN** a candidate has `type: "expression"`, `example` `Gå stille i dørene.`, a `sense` containing `fare varsomt fram`, and an `expression_examples` list

### Requirement: ordbokene orders expressions first, then examples by tier
`ordbokene` SHALL return every `expression` candidate before every `example` candidate. Expressions SHALL be ordered with those from articles matching the `pos` hint first, otherwise in dictionary order. Examples SHALL be ordered by the kaikki tiers that can apply — matching PoS with exact form, matching PoS with another form, other PoS with exact form, other PoS with another form — where the exact form is the inflected form the source fills into the example; without a hint, exact-form examples precede the rest. Within a tier, dictionary order SHALL be kept.

#### Scenario: Expressions lead
- **WHEN** `provider=ordbokene` is used for `stille` with `limit: 10`
- **THEN** no `type: "example"` candidate precedes a `type: "expression"` candidate

#### Scenario: Matching PoS examples before others
- **WHEN** `provider=ordbokene` is used for `stille` with `pos: "adjektiv"` and `limit: 10`
- **THEN** among `type: "example"` candidates, every `pos: "adjektiv"` candidate precedes every candidate with another `pos`

### Requirement: tatoeba returns typed sentences with their English translations
`tatoeba` candidates SHALL carry `source: "tatoeba"` and no `pos`. A sentence Tatoeba tags `idiom` or `proverb` SHALL have `type: "expression"` with no `sense`; every other sentence SHALL have `type: "sentence"`. Where Tatoeba links English translations to a sentence, `translations.en` SHALL be all of them joined with `/`; otherwise `translations` is omitted. Other community tags SHALL have no effect.

#### Scenario: All linked translations joined
- **WHEN** `provider=tatoeba` is used for `rett` with `limit: 10`
- **THEN** the candidate `Du har rett.` has `translations` `{en: "You're right./You are right."}` (in Tatoeba's link order)

#### Scenario: Sentences are typed
- **WHEN** `provider=tatoeba` is used for `stille`
- **THEN** every candidate's `type` is `sentence` or `expression`, and none carries `pos`

### Requirement: tatoeba orders expressions, then exact-form sentences
`tatoeba` SHALL return every `expression` before every `sentence`. Within each type, sentences containing the queried form exactly (as a whole word, case-insensitively) SHALL precede sentences matched only through another inflected form; within that, the corpus ranking applies. The `pos` hint SHALL have no effect on order.

#### Scenario: Exact form first
- **WHEN** `provider=tatoeba` is used for `stille` with `limit: 10`
- **THEN** no `type: "sentence"` candidate lacking the whole word `stille` precedes one containing it

### Requirement: leipzig returns corpus sentences and collocation expressions
`leipzig` sentence candidates SHALL have `type: "sentence"`, `source` naming the corpus, and no `pos` or `translations`. Lines containing a photo caption marker (`Foto:`, `Illustrasjon:`, `Arkivfoto:`), `Kopier lenkeadresse`, a byline `Av <Name> <Name>` not at the sentence start, a leading date-and-time stamp, or listed web boilerplate SHALL be excluded.

`leipzig` SHALL also return up to five `type: "expression"` candidates built from the corpora's adjacent-word collocation statistics: pairs in which one word is any inflected form of the queried word and the partner is not punctuation, the infinitive marker, a conjunction, an article or determiner, a subject pronoun or an auxiliary. Each has `example` = the pair in corpus order, no `sense`, and `expression_examples` = up to three corpus sentences containing that pair.

#### Scenario: Collocation expression
- **WHEN** `provider=leipzig` is used for `stille` with `limit: 10`
- **THEN** a candidate has `type: "expression"` and `example` `Stille opp.` with a non-empty `expression_examples`, and no expression's `example` is `Å stille.`

#### Scenario: Caption and byline junk excluded
- **WHEN** `provider=leipzig` is used for `stille` with `limit: 10`
- **THEN** no candidate's `example` contains `Foto:`, `Kopier lenkeadresse` or begins with `Av ` followed by two capitalised names

### Requirement: Corpus providers rank the exact queried form above other inflections
`tatoeba` and `leipzig` SHALL return every `expression` before every `sentence`, and among sentences SHALL place every sentence containing the queried form exactly (whole word, case-insensitive) before any sentence matched only through another inflected form; the corpus ranking applies within each group. Among `leipzig` expressions, pairs containing the exact queried form SHALL precede pairs with another form.

#### Scenario: Inflections still match, ranked lower
- **WHEN** `provider=leipzig` (or `tatoeba`) is used for `mann` with `limit: 10`
- **THEN** sentences containing `mannen` or `menn` may be returned, but none precedes a sentence containing the whole word `mann`

### Requirement: dictcc_api returns dict.cc's multi-word entries as expressions
`/examples` SHALL be backed additionally by `dictcc_api`: the queried word resolved to its lemma(s) through Ordbank, then dict.cc's DE↔NO and EN↔NO entries for it that consist of two or more words (dict.cc's "N Words" sections); its one-word headword entries SHALL NOT contribute. Every candidate SHALL have `type: "expression"` and no `expression_examples`. `example` SHALL be the Norwegian phrase with every bracketed `[…]` and braced `{…}` annotation removed. A bracketed Norwegian meaning gloss SHALL become `sense` (several joined `; `); dict.cc's register and usage labels (such as `idiom`, `uform.`, `fig.`, `vulg.`) and gender marks SHALL be dropped. `pos` SHALL follow dict.cc's entry type (`verb`, `noun` → `substantiv`, `adj` → `adjektiv`, `adv` → `adverb`) and SHALL be omitted for its untyped "others" entries. Entries with an identical cleaned phrase SHALL be one candidate, whose `translations.en` holds the EN↔NO English texts and `translations.de` the DE↔NO German texts, each joined `/`. `audio: true` SHALL be set when one of its entries has a human Norwegian recording; no audio SHALL be downloaded by `/examples`. Candidates SHALL be ordered by the `pos` hint (matching first, never filtering), then fewer words first, then dict.cc's order. Only `lang=nb` is supported.

#### Scenario: Multi-word entries only, all expressions
- **WHEN** `provider=dictcc_api` is used for `stille` with `limit: 10`
- **THEN** every candidate has `type: "expression"`, none is the single word `stille`, and `Ti nå stille!` carries `translations` `{en: "Shut up!", de: "Schweig!/Sei still!"}`

#### Scenario: Glosses kept, labels dropped
- **WHEN** `provider=dictcc_api` is used for `stille`
- **THEN** no `example` contains `[` or `{`, the candidate for `å stille noen opp mot veggen` has `sense` `for å bli henrettet`, and no `sense` contains `idiom`

#### Scenario: Others carry no PoS
- **WHEN** `provider=dictcc_api` is used for `stille`
- **THEN** `Sitt stille!` has no `pos` and the candidate for `å stille et spørsmål` has `pos: "verb"`

#### Scenario: Audio is flagged, not fetched
- **WHEN** `provider=dictcc_api` is used for `stille`
- **THEN** the candidate for `å stille om` has `audio: true` and carries no audio bytes or hashes

#### Scenario: Inflected query
- **WHEN** `provider=dictcc_api` is used for `stilte`
- **THEN** the same candidates as for `stille` are returned

### Requirement: Noun candidates are ordered by the article in the query
A provider whose source attributes gender to a noun entry (`dictcc_api`'s
`{…}` marks, `ordbokene`'s and `lexin`'s articles) SHALL order candidates
whose gender matches the article in `query` ahead of the others, after the
`pos` hint has been applied and before the provider's own ranking keys. No
candidate SHALL be dropped on account of gender, and no `gender` request
field SHALL be accepted (`candidate-contract`). A noun candidate MAY carry
`gender` as an article, display-only.

#### Scenario: The neuter sense's examples lead
- **WHEN** `/examples` is called with `query: "et fyr"` against a provider holding both the masculine and the neuter article of `fyr`
- **THEN** the neuter article's examples precede the masculine article's, and the masculine ones are still present

#### Scenario: No article, no gender ordering
- **WHEN** the same call is made with `query: "fyr"`
- **THEN** the provider's own ranking decides, and both articles' examples are present
