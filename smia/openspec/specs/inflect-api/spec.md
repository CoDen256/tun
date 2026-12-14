## Purpose

`POST /inflections` looks up Norwegian inflection candidates for a surface form, following the `lookup-cache` contract. Returns candidates, never a single auto-picked answer, because Norwegian surface forms are often genuinely ambiguous.

## Requirements

### Requirement: Inflection lookup returns candidates, never one answer
`POST /inflections` SHALL accept `{query, lang, provider, pos?}` and return `{provider, detected, candidates: [{headword, pos, paradigm}]}`. The system SHALL NOT drop a candidate on the basis of part of speech or gender. All matches are returned, ordered per Requirement: Candidates are ranked by part of speech, gender and lemma.

`detected` SHALL report **only what the query's text says** (norwegian-input: One reading of a query's article, infinitive marker, particle and complement): `{pos?, lemma, article?, particle?, complement?}`, where `lemma` is the bare word (no `å`, no article, no particle, no complement), `pos` is present only when the text signals it, `article` is echoed as typed, and absent keys are omitted rather than `null`. `detected` SHALL NOT be filled from the `pos` hint or from any candidate. There SHALL be no `gender` key in `detected`.

A candidate's `pos` SHALL be a single canonical value (a string), and a candidate SHALL NOT carry `gender` (candidate-contract exceptions).

#### Scenario: Ambiguous surface form
- **WHEN** `/inflections` is called with `query: "skinner"`
- **THEN** `candidates` contains a candidate with `pos: "verb"` and headword `å skinne`, and one with `pos: "substantiv"` and headword `en/ei skinne`

#### Scenario: Unambiguous surface form
- **WHEN** `/inflections` is called with a query that maps to exactly one lemma, part of speech and gender class
- **THEN** the response's `candidates` array contains exactly one entry

#### Scenario: Unknown word
- **WHEN** `/inflections` is called with a query not found by the named provider
- **THEN** the system returns `{provider, detected, candidates: []}` (a valid, cacheable negative result, not an error)

#### Scenario: Legacy field rejected
- **WHEN** a request carries `word` and no `query`
- **THEN** the request is rejected with a client error

#### Scenario: Detected is the text only
- **WHEN** `/inflections` is called with `query: "kastet"` and no hint
- **THEN** `detected` is exactly `{lemma: "kastet"}`

#### Scenario: Detected splits the query
- **WHEN** `/inflections` is called with `query: "å stille opp (med)"`
- **THEN** `detected` is `{pos: "verb", lemma: "stille", particle: "opp", complement: "med"}`

### Requirement: Paradigm shape matches stabbur's storage model
A `/inflections` candidate SHALL carry `headword`, `pos`, and a `paradigm` whose keys are the slot names stabbur stores for that part of speech, **in this order**:

- `substantiv`: `article`, `sg_indef`, `sg_def`, `pl_indef`, `pl_def`
- `verb`: `infinitiv`, `presens`, `preteritum`, `perfektum`, `presens_partisipp`, `perfektum_partisipp`, `perfektum_partisipp_nøytrum`, `perfektum_partisipp_flertall`
- `adjektiv`: `positiv`, `nøytrum`, `flertall`, `komparativ`, `superlativ`
- `adverb`: `form`, `komparativ`, `superlativ`
- every other part of speech: an empty `paradigm`

The response SHALL present the paradigm's keys in that order, including when it is served from the cache. A slot the source has no form for SHALL be absent, never filled by copying another slot. `infinitiv` SHALL always begin with `å ` and `perfektum` SHALL always begin with `har `; no other slot carries an auxiliary or marker.

There SHALL be one candidate per lemma × part of speech × gender class (`en`/`ei` one class, `et` another), variants joined with `/` and no spaces, the et/en-form first, a merged masculine/feminine article reading `en/ei`. Two candidates with the same `headword`, `pos` and `paradigm` SHALL be returned as one; same-spelled lemmas whose paradigms differ SHALL stay separate.

`headword` SHALL be the citation form: for a verb `å` + the infinitive including any particle; for an adjective the positiv; for a noun the article followed by the indefinite singular; otherwise the provider's headword. It SHALL never be the query when the query is an inflected form.

#### Scenario: Spelling variants merge into one candidate
- **WHEN** `provider=ordbank` is asked for `query: "kaste"`
- **THEN** exactly one verb candidate is returned, with `infinitiv: "å kaste"`, `preteritum: "kastet/kasta"` and `perfektum: "har kastet/kasta"`

#### Scenario: Masculine and feminine paradigms merge, neuter stays apart
- **WHEN** `provider=ordbank` is asked for `query: "ting"`
- **THEN** one candidate carries `article: "en"` (or `en/ei`), and a separate candidate carries `article: "et"`

#### Scenario: Same-spelled lemmas with different forms stay apart
- **WHEN** `provider=ordbank` is asked for `query: "bok"`
- **THEN** exactly two substantiv candidates are returned, both with headword `en/ei bok`, one with `pl_indef: "bøker"` and one with `pl_indef: "boker"`

#### Scenario: A two-gender noun keeps both articles
- **WHEN** a provider holds the noun `do` with both an `en` and an `et` paradigm
- **THEN** two candidates are returned, one with `article: "en"` and one with `article: "et"`, each with `sg_indef: "do"`

#### Scenario: A single-gender noun is unaffected
- **WHEN** a provider holds a noun with paradigms of one gender class only
- **THEN** exactly one candidate is returned for that lemma, its `article` that class's article

#### Scenario: Identical homographs collapse
- **WHEN** `provider=ordbank` is asked for `query: "stille"`
- **THEN** exactly one adjektiv candidate is returned, and no two candidates share headword, pos and paradigm

#### Scenario: Grammar order
- **WHEN** any noun candidate is returned
- **THEN** its paradigm's keys appear in the order `article, sg_indef, sg_def, pl_indef, pl_def`

#### Scenario: Headword is the citation form
- **WHEN** any provider is asked for `query: "kastet"`
- **THEN** no candidate has headword `kastet`, and the verb candidate's headword is `å kaste`

### Requirement: Text signals part of speech and gender
The provider SHALL read the query per norwegian-input: One reading of a query's article, infinitive marker, particle and complement. The complement SHALL be ignored for lookup. A multi-word headword the provider holds SHALL be used as is, with the provider's own forms. Otherwise a particle verb SHALL be inflected on its head verb, and the particle SHALL be carried, after the verb form, through `infinitiv`, `presens`, `preteritum` and `perfektum` only. When smia carries the particle itself, `presens_partisipp`, `perfektum_partisipp`, `perfektum_partisipp_nøytrum` and `perfektum_partisipp_flertall` SHALL be absent.

#### Scenario: Particle carried through the finite forms
- **WHEN** `provider=ordbank` is asked for `query: "å ta på"`
- **THEN** the first candidate is a verb with headword `å ta på`, `infinitiv: "å ta på"`, `presens: "tar på"`, `preteritum: "tok på"` and `perfektum: "har tatt på"`, and it has no participle slot

#### Scenario: Complement ignored
- **WHEN** `provider=ordbank` is asked for `query: "ta (på)"`
- **THEN** the first candidate has headword `å ta`, and no slot contains `på`

#### Scenario: Provider headword used for a multi-word verb
- **WHEN** `provider=kaikki` is asked for `query: "ta opp"`
- **THEN** the first candidate is the kaikki `ta opp` entry, with headword `å ta opp`

### Requirement: Candidates are ranked by part of speech, gender and lemma
Candidates SHALL be ordered by these keys, most significant first: part of speech matches the hint (or, without a hint, the text's signal); gender class matches the query's article; the looked-up word is the candidate's lemma rather than only one of its forms. A key the request gives no signal for SHALL be neutral. The set of candidates SHALL be identical with and without a hint. The hint SHALL NOT change `detected`.

#### Scenario: Hint reorders
- **WHEN** `provider=ordbank` is asked for `query: "kastet"` with `pos: "verb"`, and again with `pos: "substantiv"`
- **THEN** the first response starts with headword `å kaste` and the second with `et kast`, both hold the same candidates, and both have `detected: {lemma: "kastet"}`

#### Scenario: Article reorders
- **WHEN** `provider=ordbank` is asked for `query: "et ting"`
- **THEN** the first candidate carries `article: "et"`

### Requirement: Provider set is ordbank and kaikki
`/inflections` SHALL be backed by exactly `ordbank` and `kaikki`. kaikki SHALL map `participle,present` to `presens_partisipp` and never into `presens`; SHALL fill `flertall` with plural forms only and `superlativ` with the indefinite superlative only; SHALL give a noun without a recorded single gender (`f or m`) the article `en/ei`; and SHALL resolve a "form of" entry (an imperative, an alternative form, a feminine form) to the candidate of the lemma it names rather than returning it as its own lemma.

#### Scenario: dict.cc is not an inflections provider
- **WHEN** `/inflections` is called with `provider: "dictcc_api"`
- **THEN** the request is rejected as an unknown provider

#### Scenario: kaikki present participle
- **WHEN** `provider=kaikki` is asked for `query: "kaste"`
- **THEN** the verb candidate has `presens: "kaster"` and `presens_partisipp: "kastende"`

#### Scenario: kaikki form-of entry redirected
- **WHEN** `provider=kaikki` is asked for `query: "hus"`
- **THEN** no candidate is a verb with `infinitiv: "hus"`, and a verb candidate with headword `å huse` is present
