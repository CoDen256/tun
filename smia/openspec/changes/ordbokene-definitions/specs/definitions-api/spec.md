# Spec Delta — definitions-api

These deltas build on `definitions-split`'s version of this capability (still
unarchived). They add a provider; they change none of its existing
requirements.

## ADDED Requirements

### Requirement: ordbokene answers Norwegian definitions on nb→nb only
`provider=ordbokene` SHALL support only the `nb→nb` pair; any other pair SHALL
be rejected as an unsupported pair (a 4xx caller error), as `lexin` is. The
nynorsk dictionary SHALL NOT be reached: no `nn` pair is introduced by this
provider on this or any kind.

It SHALL answer from ordbokene's article API — a search for the headword
followed by one article fetch per returned article id — reading the
`explanation` nodes of each article's definitions.

An article SHALL contribute only when its lemma, with any parenthesised group
removed and then with a leading article or infinitive marker and case removed,
**equals** the request's `headword`. ordbokene resolves inflected forms
server-side and therefore returns articles for other lemmas; those SHALL NOT
contribute. Every homograph article of the matching lemma SHALL contribute.

A `sub_article` node SHALL contribute no candidate: it is a superset of the
headword, which Requirement: dict.cc matches the headword exactly, never a
superset forbids on this kind. Such entries remain available on `/examples`.

#### Scenario: Monolingual pair
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb)
- **THEN** candidates are returned, each with a `definition` in Norwegian

#### Scenario: Other pairs rejected
- **WHEN** `ordbokene` is asked for `fyr` (nb→en)
- **THEN** the response is the unsupported-pair error

#### Scenario: Inflection-resolved lemmas are dropped
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), for which ordbokene also returns the article for `fyre`
- **THEN** no candidate's `entry` is `fyre`

#### Scenario: Inflected query finds nothing
- **WHEN** `ordbokene` is asked for `stilte` (nb→nb)
- **THEN** the response is `{provider:"ordbokene", headword:"stilte", candidates: []}` with HTTP 200

#### Scenario: All homographs contribute
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose lemma `fyr` has three homograph articles
- **THEN** candidates from all three are returned, and no candidate carries a homograph index in any field

#### Scenario: Expressions are not definitions of the word
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose article nests the sub-articles `ta fyr`, `gi fyr` and `i fyr og flamme`
- **THEN** no candidate's `entry` is any of those

### Requirement: An ordbokene candidate is one definition node
For `provider=ordbokene`, a definition node SHALL be one candidate when it
carries at least one explanation of its own, and SHALL be recursed into rather
than emitted when it carries none. This is what makes an article's numbered
senses — and not its grouping wrapper — the candidates.

A node whose only explanation is a part-of-speech switch note (an explanation
naming a part of speech and ending in a colon) SHALL yield no candidate, since
that note is not sense text.

`definition` SHALL be the node's explanations, each with its placeholders
resolved, joined with `; ` and whitespace-collapsed. A placeholder referring
to another article SHALL resolve to that article's **lemma alone**: the
homograph index and definition order ordbokene publishes alongside the
reference SHALL NOT appear in any field. An explanation whose placeholder
count does not match its available substitutions SHALL be dropped; if every
explanation of a node is dropped that way, the node yields no candidate.

A definition whose explanation is only a cross-reference SHALL be kept, with
the referenced lemma as its `definition`.

`entry` SHALL be the article's lemma as written. `pos` SHALL be the scalar
canonical value derived from the article's paradigm tags. Candidates SHALL be
returned with `pos` blocks already contiguous, in ordbokene's own article and
definition order within each block.

#### Scenario: One bruk, one candidate
- **WHEN** `ordbokene` is asked for `stille` (nb→nb), whose verb article holds three numbered senses
- **THEN** three `verb` candidates come from that article, with `definition` values `stanse, stagge; tilfredsstille`, `dempe, lindre` and `stemme`, in that order

#### Scenario: Reference decorations are absent
- **WHEN** that first candidate is returned, and ordbokene publishes its first reference with homograph index 2 and definition order 2
- **THEN** its `definition` is `stanse, stagge; tilfredsstille` with no digits and no parentheses

#### Scenario: Wrapper nodes are not candidates
- **WHEN** `ordbokene` is asked for `stille` (nb→nb)
- **THEN** no candidate has an empty `definition`, and no candidate's `definition` is the concatenation of all three senses

#### Scenario: Flat articles work the same way
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose first article puts its explanation directly under the article body with no wrapper
- **THEN** a candidate with `definition: "mann, kar"` is returned

#### Scenario: Part-of-speech switch notes yield nothing
- **WHEN** an article nests a sub-definition whose only explanation is `brukt som adverb:`
- **THEN** no candidate carries `brukt som adverb` as its `definition`

#### Scenario: Cross-reference definitions are kept
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb), whose second article defines its three senses purely by reference
- **THEN** candidates with `definition` values `ild`, `fyrrom` and `fyringsanlegg` are returned

### Requirement: ordbokene labels and the article come from its published data
For `provider=ordbokene`, `senses` SHALL be at most one member in the
notation of Requirement: Senses are one bracket carrying labels and the
article.

The `{article}` SHALL be derived from the lemma's paradigm tags: a masculine
paradigm gives `en`, a feminine `ei`, a neuter `et`, and a lemma carrying both
a feminine and a masculine paradigm gives `en/ei`. Duplicate paradigms of one
gender SHALL yield one article. A non-noun SHALL yield none.

A `[…]` label SHALL be the leading `… :` prefix of an explanation, read
**after** placeholder resolution and written in ordbokene's own wording. An
abbreviation inside that prefix SHALL be written as the expansion published by
ordbokene's concepts table.

*(Narrowed during implementation, 2026-12-08. This requirement was drafted
with two label sources — the colon prefix, and separately any abbreviation of
class `domain` or `rhetoric`. All 19 such abbreviations found live across 30
words are themselves colon-terminated (`$: strøm av …` with `fys`, `i $:`
with `mus`), so the class-routed branch would never have fired. The concepts
table is still what supplies the expansion; it is no longer consulted for
which text is a label. The scenarios below are unchanged and all still hold.)*

An abbreviation that is not inside such a prefix SHALL remain inline in the
definition text. `senses` SHALL be omitted entirely when it would carry
neither a label nor an article.

#### Scenario: Gender from the paradigm
- **WHEN** `ordbokene` is asked for `fyr` (nb→nb)
- **THEN** the `mann, kar` candidate's `senses` is `["{en}"]` and the lighthouse candidate's is `["{et}"]`

#### Scenario: Two paradigms, one article string
- **WHEN** `ordbokene` is asked for `bok` (nb→nb), whose lemma carries a feminine and a masculine paradigm
- **THEN** the first candidate's `senses` is `["{en/ei}"]`, not two members

#### Scenario: A domain label is lifted out of the text
- **WHEN** `ordbokene` is asked for a word one of whose explanations reads `i medisin: svikt i evnen til å holde på urin og avføring`
- **THEN** that candidate's `definition` is `svikt i evnen til å holde på urin og avføring` and its `senses` carries the label `i medisin`

#### Scenario: Connectives stay in the text
- **WHEN** an explanation uses the abbreviation for `eller` or `jamfør`, whose class is `relation`
- **THEN** that word appears inside the `definition` and not as a label

#### Scenario: Nothing to say
- **WHEN** an ordbokene verb candidate has no domain, rhetoric or prefix label
- **THEN** it has no `senses` key at all

#### Scenario: The ordering layer is unchanged
- **WHEN** `ordbokene` is asked for `et fyr` (nb→nb)
- **THEN** the first candidate is the neuter one, by the same article-ordering rule that serves dict.cc
