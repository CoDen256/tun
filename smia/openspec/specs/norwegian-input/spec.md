## Purpose

The shared Norwegian query-preparation layer every other capability's
providers consume: how a caller-supplied Norwegian word or phrase is
turned into an ordered list of query variants (article/infinitive-prefix
stripping, additive case folding) before it reaches a provider, and how a
phrase is tokenized into its words. Lives in `norwegian.py` at the repo
root — infrastructure, not a provider itself.

## Requirements

### Requirement: Query preparation produces variants, never a rewritten query
The system SHALL provide one shared Norwegian query-preparation facility that, given a caller-supplied word or phrase, returns an **ordered list of query variants** rather than a single rewritten string. The caller's original string SHALL always be the first variant. Variants SHALL be deduplicated, preserving first occurrence order.

No provider SHALL replace a caller's query with a prepared form. A provider that consumes this facility SHALL query every variant and merge the results, so that no lookup which succeeds against the caller's literal string can be made to fail by query preparation.

Ordering SHALL be most-faithful-to-the-caller first: the as-given string, then case-folded and/or prefix-stripped derivations.

#### Scenario: A single lowercase word yields one variant
- **WHEN** the facility is given `"kalv"`
- **THEN** it returns exactly `["kalv"]`, so a consuming provider performs the same single lookup it performs today

#### Scenario: The caller's original is always queried
- **WHEN** the facility is given any input that produces more than one variant
- **THEN** the first variant is the caller's string unchanged

#### Scenario: Variants are deduplicated
- **WHEN** two preparation steps would produce the same string (e.g. an already-lowercase input that is also case-folded)
- **THEN** that string appears exactly once in the returned list

### Requirement: Norwegian article and infinitive prefixes are stripped into an additional variant
The facility SHALL add a prefix-stripped variant when, and only when, **both** of the following hold:

- the input has two or more whitespace-separated tokens, and
- the first token, compared case-insensitively, is one of `en`, `ei`, `et`, or `å`.

At most one prefix SHALL be stripped per input. The unstripped input SHALL remain in the variant list.

The two-token minimum is normative, not an optimisation: both `å` (a small river) and `en` (juniper) are standalone Norwegian nouns, and a bare one-token input SHALL therefore be left alone.

`en`/`ei`/`et` are indefinite articles and `å` is the infinitive marker; they are covered by one rule because the surface operation is identical, not because they share a part of speech.

#### Scenario: An indefinite noun phrase gains a bare-noun variant
- **WHEN** the facility is given `"en kalv"`
- **THEN** it returns `["en kalv", "kalv"]`

#### Scenario: Each Norwegian gender's article is recognised
- **WHEN** the facility is given `"ei bok"` or `"et hus"`
- **THEN** it returns `["ei bok", "bok"]` and `["et hus", "hus"]` respectively

#### Scenario: An infinitive gains a bare-verb variant
- **WHEN** the facility is given `"å komme"`
- **THEN** it returns `["å komme", "komme"]`

#### Scenario: A bare article or marker is not stripped
- **WHEN** the facility is given `"å"` or `"en"`
- **THEN** it returns exactly `["å"]` / `["en"]`, because each is itself a Norwegian noun and there is no following token

#### Scenario: Only one prefix is stripped
- **WHEN** the facility is given `"en å"`
- **THEN** it returns `["en å", "å"]` and does not continue stripping

#### Scenario: A phrase whose first token is not a recognised prefix is unchanged
- **WHEN** the facility is given `"god morgen"`
- **THEN** it returns exactly `["god morgen"]`

#### Scenario: Part of speech is not consulted
- **WHEN** the facility is given any qualifying input
- **THEN** the stripped variant is produced from the surface form alone, without requiring or inferring a part of speech — no request contract in this service carries one

### Requirement: Case folding is additive and never replaces the caller's casing
The facility SHALL add a lowercased variant when it differs from the input, and SHALL NOT substitute it for the input. Case folding and prefix stripping SHALL compose, producing the cross product of both operations with the as-given form first in each dimension.

This is normative because the configured lexicons genuinely contain capitalised headwords — proper nouns and abbreviations — so a lookup that only ever queried a lowercased form would fail for entries that resolve today.

#### Scenario: A capitalised word keeps its original casing first
- **WHEN** the facility is given `"Kalv"`
- **THEN** it returns `["Kalv", "kalv"]`, in that order

#### Scenario: Case folding and prefix stripping compose
- **WHEN** the facility is given `"En Kalv"`
- **THEN** it returns `["En Kalv", "en kalv", "Kalv", "kalv"]`

#### Scenario: A capitalised headword still resolves
- **WHEN** a provider is asked for a word whose lexicon entry is capitalised (e.g. a place name) and the caller supplied that capitalisation
- **THEN** the as-given variant matches the entry, and the lowercased variant's failure to match does not suppress it

### Requirement: Phrase tokenization rules
The facility SHALL provide a tokenizer that splits a Norwegian phrase into lookup tokens, for use by endpoints that decompose a phrase into its words. The rules are:

- Split on whitespace.
- Strip leading and trailing punctuation from each token (at minimum `.` `,` `!` `?` `:` `;` and quotation marks and parentheses).
- Hyphens SHALL NOT be split points — a hyphenated compound is one token.
- Digit-only tokens SHALL be dropped.
- Tokens that are empty after punctuation stripping SHALL be dropped.
- The reflexive pronoun `seg` SHALL be treated as an ordinary token and kept; it is a legitimate standalone lookup.

The tokenizer SHALL NOT apply the article/infinitive prefix rule itself. Composing tokenization with prefix stripping is the consuming endpoint's decision.

#### Scenario: A two-word phrase splits into its words
- **WHEN** the tokenizer is given `"god morgen"`
- **THEN** it returns `["god", "morgen"]`

#### Scenario: A hyphenated compound stays whole
- **WHEN** the tokenizer is given `"sju-åtte"`
- **THEN** it returns `["sju-åtte"]`, not `["sju", "åtte"]`

#### Scenario: Digits are dropped
- **WHEN** the tokenizer is given `"klokka 5"`
- **THEN** it returns `["klokka"]`

#### Scenario: The reflexive is kept
- **WHEN** the tokenizer is given `"anstrenge seg"`
- **THEN** it returns `["anstrenge", "seg"]`

#### Scenario: Trailing punctuation is stripped
- **WHEN** the tokenizer is given `"god morgen!"`
- **THEN** it returns `["god", "morgen"]`

#### Scenario: Tokenization does not strip prefixes
- **WHEN** the tokenizer is given `"en kalv"`
- **THEN** it returns `["en", "kalv"]` — the prefix rule is a separate, caller-chosen step

### Requirement: Providers merge across variants using their own result identity
A provider consuming the variant list SHALL deduplicate merged results using that provider's established notion of result identity, and SHALL NOT introduce a separate fuzzy-matching or similarity step. Results from different variants that are genuinely different entries SHALL all survive as separate candidates, consistent with this service's rule that a provider returns candidates rather than picking one answer.

For a provider whose lookup already fans out over several datasets, the variant list SHALL cross that fan-out, and the provider's existing partial-failure rule SHALL carry over unchanged: one failing combination contributes no candidates, and the lookup fails only if every combination fails.

#### Scenario: Variants resolving to the same entry collapse
- **WHEN** both the as-given and the prefix-stripped variant resolve to the same entry at a provider
- **THEN** that entry appears once in `candidates`, not twice

#### Scenario: Variants resolving to different entries both survive
- **WHEN** a provider has an entry for `"en gang"` and a different entry for `"gang"`
- **THEN** both appear as separate candidates and the system does not choose between them

#### Scenario: Variant fan-out crosses dataset fan-out
- **WHEN** a provider that already queries several datasets per lookup is given a two-variant input
- **THEN** it queries each (dataset, variant) combination

#### Scenario: One variant's failure does not fail the lookup
- **WHEN** one (dataset, variant) combination fails with a provider error while another succeeds
- **THEN** the successful combination's candidates are returned rather than the whole lookup failing

#### Scenario: All combinations failing fails the lookup
- **WHEN** every (dataset, variant) combination fails with a provider error
- **THEN** the lookup raises a provider error, as it does today for a single failing lookup

### Requirement: Query preparation does not affect cache identity
Query preparation SHALL happen below the lookup cache, leaving the cache key as the hash of the caller's raw input. Two requests differing only in a prefix or in casing SHALL therefore remain distinct cache entries with distinct resource ids, even when they resolve to identical payloads.

This keeps the caller's actual request recoverable from its resource id, consistent with the service's rule that every response records what was asked and which provider answered.

#### Scenario: Citation form and bare lemma are distinct resources
- **WHEN** a caller requests `"en kalv"` and another requests `"kalv"` for the same kind and provider
- **THEN** the two receive different resource ids, each resolvable via `GET /<kind>/{id}`, even though their payloads match

#### Scenario: Preparation is invisible to the request contract
- **WHEN** query preparation is applied for any kind
- **THEN** the request and response shapes for that kind are unchanged

### Requirement: A provider's own headword is compared with parenthesised groups removed
The facility SHALL provide the comparison form used when a provider's stored headword is matched against a request's `headword`: every parenthesised group removed, then a leading `å `, a leading `en`/`ei`/`et`, surrounding whitespace, punctuation and letter case removed. A dictionary that records an optional complement in its oppslagsord (LEXIN's `stille opp (for)`) SHALL therefore match a query that omits it.

This applies to the **provider's** side only. The query's own reading is unchanged: `parse_query` continues to read a parenthesised group in the query as the `complement` (`inflections-afterfixes`), and that reading is not affected.

The rule SHALL NOT introduce any other partial match. Particles remain significant on both sides, and a provider headword carrying extra words outside parentheses SHALL NOT match.

#### Scenario: Optional complement in the stored headword
- **WHEN** a provider's headword is `stille opp (for)` and the request's headword is `stille opp`
- **THEN** they compare equal

#### Scenario: The particle still separates
- **WHEN** a provider's headword is `stille` and the request's headword is `stille opp`, or the reverse
- **THEN** they do not compare equal

#### Scenario: Extra words outside parentheses do not match
- **WHEN** a provider's headword is `stille opp noen` and the request's headword is `stille opp`
- **THEN** they do not compare equal

#### Scenario: The query's own parentheses are unchanged
- **WHEN** `/inflections` is called with `query: "glad (i)"`
- **THEN** `detected.complement` is still `i`, exactly as before

### Requirement: One reading of a query's article, infinitive marker, particle and complement
Every kind SHALL read `query` with one parser, following the stabbur note-text convention:
- a leading `å` SHALL signal `verb`;
- a leading `en`, `ei`, `et` or `en/ei` SHALL signal `substantiv` and SHALL be kept, as typed, as the query's article;
- a parenthesised part SHALL be the query's **complement** (a preposition or any optional extra). It SHALL NOT be used for lookup;
- everything after the first word, outside parentheses, SHALL be the **particle** (one or more words, e.g. `seg ned`). A query with a particle SHALL signal `verb`, with or without `å`;
- no fixed particle word list SHALL decide what is a particle.

#### Scenario: Particle and complement
- **WHEN** the query is `å stille opp (med)`
- **THEN** it reads as verb, bare word `stille`, particle `opp`, complement `med`

#### Scenario: Multi-word particle
- **WHEN** the query is `å legge seg ned`
- **THEN** the particle is `seg ned`

#### Scenario: Particle verb without å
- **WHEN** the query is `ta opp`
- **THEN** it reads as verb, bare word `ta`, particle `opp`

#### Scenario: Complement on an adjective
- **WHEN** the query is `glad (i)`
- **THEN** it reads with bare word `glad`, complement `i`, no particle and no part of speech

#### Scenario: en/ei prefix accepted
- **WHEN** the query is `en/ei bok`
- **THEN** it reads as substantiv, bare word `bok`, article `en/ei`

### Requirement: Slash-joined articles are articles
The facility SHALL treat a first token made of two or more of `en`, `ei`,
`et` joined by `/`, in any order and compared case-insensitively, exactly as
it treats a bare `en`/`ei`/`et`. Such a token SHALL be stripped into the
prefix-stripped variant and SHALL be reported as the query's article. It
SHALL never be read as a verb or a particle. The two-token minimum applies
unchanged.

#### Scenario: en/ei gains a bare-noun variant
- **WHEN** the facility is given `"en/ei utfordring"`
- **THEN** its variants include `"utfordring"` and its parsed article is `en/ei` with base `utfordring`

#### Scenario: Reversed order is an article too
- **WHEN** the facility is given `"ei/en utfordring"` or `"en/et skrik"`
- **THEN** the parsed article is `ei/en` / `en/et`, the base is `utfordring` / `skrik`, and no particle or verb part of speech is reported

#### Scenario: A lone slash article is not stripped
- **WHEN** the facility is given `"en/ei"`
- **THEN** it returns exactly `["en/ei"]`

### Requirement: The article never reaches a provider's lookup
Every provider of `/definitions`, `/expressions`, `/tts`, `/ipa` and
`/inflections` SHALL find the entries for a query's base form when the query
starts with any article, bare or slash-joined. The article SHALL influence
only candidate order.

#### Scenario: dict.cc answers a slash-article noun
- **WHEN** `/definitions` is called with `{query: "en/ei utfordring", provider: "dictcc_api"}`
- **THEN** the answer holds the same candidates as for `{query: "utfordring"}`
