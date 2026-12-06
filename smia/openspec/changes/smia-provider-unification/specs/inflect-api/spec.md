# Spec Delta — inflect-api

## MODIFIED Requirements

### Requirement: Inflection lookup returns candidates, never one answer
`POST /inflections` SHALL accept `{query, lang, provider, pos?}` and return `{provider, detected: {pos, lemma}, candidates: [{lemma, pos, paradigm}]}`. `query` is the caller's text as written (the field formerly named `word`, then briefly `query`; renamed once more by the 2026-12-06 unification review so every kind shares one name). The system SHALL NOT drop a candidate on the basis of part of speech or gender. All matches are returned, ordered per Requirement: Candidates are ranked by part of speech, gender and lemma, and the first candidate is the one a caller that takes one value takes.

`detected.pos` SHALL be the `pos` hint when given, else the part of speech the query signals, else the first candidate's `pos`. `detected.lemma` SHALL be the lemma as looked up, carrying a noun's article (`en bil`) — which is what makes a separate `detected.gender` unnecessary: **there SHALL be no `gender` key in `detected`** (removed 2026-12-06, operator: "it is obvious from the lemma what gender it picked"). A caller needing the gender reads the article of `detected.lemma`, or the `article` slot of the paradigm.

#### Scenario: Ambiguous surface form
- **WHEN** `/inflections` is called with `text: "skinner"`
- **THEN** `candidates` contains a `verb` candidate with lemma `skinne` and a `substantiv` candidate with lemma `en/ei skinne`

#### Scenario: Unambiguous surface form
- **WHEN** `/inflections` is called with a text that maps to exactly one lemma, part of speech and gender class
- **THEN** the response's `candidates` array contains exactly one entry

#### Scenario: Unknown word
- **WHEN** `/inflections` is called with a text not found by the named provider
- **THEN** the system returns `{provider, detected, candidates: []}` (a valid, cacheable negative result, not an error)

#### Scenario: Legacy field rejected
- **WHEN** a request carries `word` and no `query`
- **THEN** the request is rejected with a client error

### Requirement: Paradigm shape matches stabbur's storage model
A `/inflections` candidate SHALL carry `lemma`, `pos`, and a `paradigm` whose keys are exactly the slot names stabbur stores for that part of speech:

- `substantiv`: `article`, `sg_indef`, `sg_def`, `pl_indef`, `pl_def`
- `verb`: `infinitiv`, `presens`, `preteritum`, `perfektum`, `perfektum_partisipp`, `perfektum_partisipp_nøytrum`, `perfektum_partisipp_flertall`, `presens_partisipp`
- `adjektiv`: `positiv`, `nøytrum`, `flertall`, `komparativ`, `superlativ` (indefinite forms only; the definite singular and definite superlative are not part of the shape)
- `adverb`: `form`, `komparativ`, `superlativ`
- every other part of speech: an empty `paradigm`

A slot the source has no form for SHALL be absent, never filled by copying another slot.

There SHALL be one candidate per lemma × part of speech × gender class, where `en` and `ei` are one class and `et` is another. Alternative forms within one candidate SHALL be joined with `/` and no spaces, the et/en-form first; a merged masculine/feminine article SHALL read `en/ei`.

`lemma` SHALL be the base form: for a verb the infinitive without `å`, including any carried particle; for an adjective the positiv; for a noun the article followed by the indefinite singular; otherwise the headword. It SHALL never be the query when the query is an inflected form.

#### Scenario: Spelling variants merge into one candidate
- **WHEN** `provider=ordbank` is asked for `text: "kaste"`
- **THEN** exactly one `verb` candidate is returned, with `preteritum: "kastet/kasta"` and `perfektum: "kastet/kasta"`

#### Scenario: Masculine and feminine paradigms merge, neuter stays apart
- **WHEN** `provider=ordbank` is asked for `text: "ting"`
- **THEN** one candidate carries `article: "en"` (or `en/ei`) with lemma ending `ting`, and a separate candidate carries `article: "et"`

#### Scenario: Same-spelled lemmas stay apart
- **WHEN** `provider=ordbank` is asked for `text: "bok"`
- **THEN** exactly two `substantiv` candidates are returned, both with `article: "en/ei"`, one with `pl_indef: "bøker"` and one with `pl_indef: "boker"`

#### Scenario: A two-gender noun keeps both articles
- **WHEN** a provider holds the noun `do` with both an `en` and an `et` paradigm
- **THEN** two candidates are returned, one with `article: "en"` and one with `article: "et"`, each with `sg_indef: "do"`

#### Scenario: A single-gender noun is unaffected
- **WHEN** a provider holds a noun with paradigms of one gender class only
- **THEN** exactly one candidate is returned for that lemma, its `article` that class's article

#### Scenario: Lemma is the base form, not the query
- **WHEN** any provider is asked for `text: "kastet"`
- **THEN** no candidate has `lemma: "kastet"`, and the verb candidate's lemma is `kaste`

## REMOVED Requirements

### Requirement: Provider set
**Reason**: Replaced by Requirement: Provider set is ordbank and kaikki — `dictcc_api` is removed from `/inflections` (design IF1), and the kaikki rules change (IF7).
**Migration**: Callers naming `dictcc_api` for `/inflections` receive the unknown-provider error; stabbur drops it from its inflections provider list.

### Requirement: Citation-form input resolves against every inflections provider
**Reason**: Subsumed by Requirement: Text signals part of speech and gender, which also uses the article and `å` as ranking signals and renames `word` to `query`.
**Migration**: None for the caller beyond the field rename.

## ADDED Requirements

### Requirement: Text signals part of speech and gender
The provider SHALL derive part of speech and gender from the text: anything in parentheses is ignored; a leading `å` signals `verb`; a leading `en`, `ei` or `et` signals `substantiv` and that gender class; a trailing particle or `seg` signals `verb`. A multi-word headword the provider holds SHALL be used as is; otherwise a particle verb SHALL be inflected on its head verb and the particle SHALL be carried, after the verb form, through every slot.

#### Scenario: Particle carried through every form
- **WHEN** `provider=ordbank` is asked for `text: "ta på"`
- **THEN** the first candidate is a `verb` with `lemma: "ta på"`, `presens: "tar på"` and `preteritum: "tok på"`

#### Scenario: Parenthesised part ignored
- **WHEN** `provider=ordbank` is asked for `text: "ta (på)"`
- **THEN** the first candidate has `lemma: "ta"` and no slot contains `på`

#### Scenario: Provider headword used for a multi-word verb
- **WHEN** `provider=kaikki` is asked for `text: "ta opp"`
- **THEN** the first candidate is the kaikki `ta opp` entry, with lemma `ta opp`

### Requirement: Candidates are ranked by part of speech, gender and lemma
Candidates SHALL be ordered by these keys, most significant first: part of speech matches the hint (or, without a hint, the text's signal); gender class matches the text's article; the looked-up word is the candidate's lemma rather than only one of its forms. A key the request gives no signal for SHALL be neutral. The set of candidates SHALL be identical with and without a hint.

#### Scenario: Hint reorders
- **WHEN** `provider=ordbank` is asked for `text: "kastet"` with `pos: "verb"`, and again with `pos: "substantiv"`
- **THEN** the first response starts with the verb `kaste` and the second with the noun `et kast`, and both hold the same candidates

#### Scenario: Article reorders
- **WHEN** `provider=ordbank` is asked for `text: "et ting"`
- **THEN** the first candidate carries `article: "et"`

### Requirement: Provider set is ordbank and kaikki
`/inflections` SHALL be backed by exactly `ordbank` and `kaikki`. kaikki SHALL map `participle,present` to `presens_partisipp` and never into `presens`; SHALL fill `flertall` with plural forms only and `superlativ` with the indefinite superlative only; SHALL give a noun without a recorded single gender (`f or m`) the article `en/ei`; and SHALL resolve a "form of" entry (an imperative, an alternative form, a feminine form) to the candidate of the lemma it names rather than returning it as its own lemma.

#### Scenario: dict.cc is not an inflections provider
- **WHEN** `/inflections` is called with `provider: "dictcc_api"`
- **THEN** the request is rejected as an unknown provider

#### Scenario: kaikki present participle
- **WHEN** `provider=kaikki` is asked for `text: "kaste"`
- **THEN** the verb candidate has `presens: "kaster"` and `presens_partisipp: "kastende"`

#### Scenario: kaikki form-of entry redirected
- **WHEN** `provider=kaikki` is asked for `text: "hus"`
- **THEN** no candidate is a verb with `infinitiv: "hus"`, and a verb candidate with lemma `huse` is present
