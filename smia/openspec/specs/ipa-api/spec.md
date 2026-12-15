## Purpose

`POST /ipa` looks up phonemic/phonetic pronunciation for Norwegian text, following the `lookup-cache` contract. Returns one candidate per distinct pronunciation when a provider has dialect/flavour data, merging varieties that share a transcription, rather than picking one. A multi-word request is tried as a whole phrase first and, on a miss, split word-by-word, with the response shape discriminated on `mode`.

## Requirements

### Requirement: Provider set
`/ipa` SHALL be backed by exactly two providers: `nst` (the NST lexicon with its 2022
new words, alternative pronunciations and spoken dialect lexica, all local) and
`kaikki` (the kaikki.org Wiktionary dump, local). espeak-ng and every other
grapheme-to-phoneme engine are excluded: every provider is a real pronunciation
lookup. `wikipron` and `ipadict` are removed entirely. `ordbokene` and `lexin` are not
`/ipa` providers, because their pronunciations are Norwegian respellings, not IPA;
they remain providers of their other kinds.

Every provider's adapter matches a single wordform. Phrase handling lives above the
adapter layer (the phrase-first attempt, then per-group assembly), so no provider
needs to handle phrases.

#### Scenario: Catalogue
- **WHEN** `GET /providers` is called
- **THEN** the `ipa` list is exactly `kaikki` and `nst`
- **AND** `examples` still lists `ordbokene` and `lexin`, and `translations` still lists `lexin`

#### Scenario: Removed provider named
- **WHEN** `POST /ipa` names `wikipron`, `ipadict`, `ordbokene` or `lexin`
- **THEN** the request is rejected as an unknown provider

#### Scenario: No g2p fallback
- **WHEN** neither provider has an entry for the requested `query`
- **THEN** every group is empty, rather than filled by a g2p engine

#### Scenario: Multi-word support requires no adapter change
- **WHEN** a new `/ipa` provider is added with a single-wordform lookup
- **THEN** it gains phrase-first lookup and per-group assembly without implementing either, because both live above the adapter layer

### Requirement: The response is a flat candidate list carrying the dialect
`POST /ipa` SHALL accept `{query, lang, provider, pos?}` and return
`{provider, query, pos_hint?, candidates}` — one flat, ordered array, per the
`candidate-contract` rule that no kind groups candidates into keyed objects
(amended 2026-12-06; the six `groups.<dialect>` keys this change first specified
are gone).

Each candidate SHALL carry `dialect`, one of `standard`, `east`, `southwest`,
`west`, `central`, `north`. Candidates SHALL be ordered by dialect in exactly
that sequence, and within a dialect by the ordering rules below. A dialect the
provider has no data for SHALL contribute **no candidate** — the response does
not assert it; the caller knows the six dialects and renders the empty ones
itself. Candidates of different dialects SHALL NOT be merged with each other,
even when their `ipa` is identical.

A candidate's dialect SHALL be mapped from the provider's tags:
- An untagged candidate is `standard`.
- A place-level tag (Fredrikstad, Bergen, …) takes its region's dialect and is
  kept in the candidate's `place` field.
- Tags that are not dialects are not passed through. `unstressed` marks the
  provider's reduced form, which phrase assembly uses; the others (`stressed`,
  `dated`, …) are dropped.

#### Scenario: A provider without dialect data
- **WHEN** a provider with no dialect information answers `hus`
- **THEN** every candidate carries `dialect: "standard"` and no candidate carries another dialect

#### Scenario: Identical dialects stay separate
- **WHEN** nst answers `se`, whose transcription is `¹seː` in every dialect
- **THEN** six candidates are returned, one per dialect, each with `ipa: "¹seː"`

#### Scenario: Missing dialects are omitted
- **WHEN** a provider has transcriptions for `standard` and `west` only
- **THEN** `candidates` holds those two dialects' candidates, standard first, and nothing for the other four

### Requirement: Candidates carry PoS and are ordered by the hint
Each candidate SHALL be `{ipa, dialect, pos?, notation, place?}`:
- `pos` is a list in the canonical vocabulary (`candidate-contract`), omitted when the provider attributes none.
- `notation` is `phonemic` or `phonetic`.

Candidates with an identical `ipa` inside one dialect SHALL be merged, with their `pos`
lists unioned. Inside a dialect, candidates SHALL be ordered by these keys, in order:
1. the hint is contained in `pos`
2. phonetic before phonemic
3. main pronunciation before alternative pronunciations
4. region-wide before place-tagged
5. the provider's own order

No candidate SHALL be removed because of its PoS. There SHALL be no `best` flag.

A provider that attributes gender to an entry SHALL insert "the candidate's gender
matches the article in `query`" as the ordering key immediately after the PoS hint,
and MAY carry that gender on the candidate as an article, display-only. No `gender`
request field SHALL be accepted (`candidate-contract`), and no candidate SHALL be
removed on account of gender.

#### Scenario: The hint picks the toneme
- **WHEN** nst is asked for `tømmer` with `pos: "verb"`
- **THEN** the first `standard` candidate's `ipa` is `²tœmːər`, with `pos` containing `verb` and
  `substantiv`
- **AND** `¹tœmːər` (pos `substantiv`) follows it

#### Scenario: No hint keeps every candidate
- **WHEN** the same lookup is made without `pos`
- **THEN** both transcriptions are still present among the `standard` candidates

### Requirement: Multi-word text is assembled in smia per dialect
For a multi-word `query`, the system SHALL first try the whole query against
the named provider. A whole-phrase hit is returned as the provider gives it.

Otherwise the query SHALL be read with the shared `parse_query`, and **only
the head and its particle** SHALL be transcribed. A leading `å`, a leading
article (`en`/`ei`/`et`/`en/ei`) and a **parenthesised complement** SHALL be
absent from the `ipa` entirely — not rendered unstressed, not rendered in
parentheses. A dropped complement SHALL NOT make a candidate partial.

In each dialect independently:
- the **head** SHALL take its first candidate in that dialect under the
  in-dialect order **with the caller's PoS hint applied**;
- every **following** word SHALL be picked **hint-free**, so a particle or a
  reflexive pronoun is not resolved as the hinted part of speech;
- the words SHALL be joined with single spaces into exactly one assembled
  candidate.

An assembled candidate SHALL NOT carry a `tokens` field; the joined `ipa` is
the answer.

A word with no entry in a dialect SHALL make that dialect's assembled
candidate partial:
- the gap is rendered `…`;
- the candidate carries `partial: true`;
- it sorts after every non-partial candidate.

No word SHALL ever be filled from another dialect or another provider, and a
compound absent from the provider SHALL NOT be decomposed into its elements.

#### Scenario: The hint reaches the head only
- **WHEN** nst is asked for `glede seg` with `pos: "verb"`
- **THEN** the standard candidate is `²gleːdə sæ͡ɪ`
- **AND** it does not contain `seːg`, nst's verb-tagged row for `seg`

#### Scenario: Article and complement are absent
- **WHEN** nst is asked for `en bil`, and separately for `glede seg (over)`
- **THEN** the first standard candidate is `¹bɪːl`, containing no `ən`
- **AND** the second is `²gleːdə sæ͡ɪ`, containing no `(`, `)` or `oːvər`

#### Scenario: A compound the provider lacks
- **WHEN** nst is asked for `bokhyllestativ`, which it has no entry for
- **THEN** the response is `{"candidates": []}`
- **AND** no transcription assembled from `bokhylle` and `stativ` is returned

#### Scenario: A word missing in a group
- **WHEN** a provider knows one word of a two-word phrase only in `standard`, and the
  other word in `east`
- **THEN** the east group's candidate has `…` in place of the missing word and
  carries `partial: true`

### Requirement: IPA notation is unified across providers
Every candidate's `ipa` SHALL use:
- `¹` for toneme 1 and `²` for toneme 2, immediately before the stressed
  syllable;
- `ˈ` before a stressed syllable whose toneme the provider does not give;
- `ˌ` for secondary stress;
- no `/…/` or `[…]` delimiters;
- no syllable dots;
- never `'` (U+0027) or `"` (U+0022), which this change retires.

The mark SHALL be placed before the **stressed syllable**, not before the
whole transcription, so that the mark carries the stress position as well as
the tone.

A transcription of a **single syllable** SHALL carry whatever tone the source
gives it, exactly as a polysyllabic one does. The system SHALL NOT downgrade a
monosyllabic toneme to `ˈ` and SHALL NOT drop its mark: a monosyllabic toneme 1
is the correct neutralised realisation, and a monosyllabic toneme 2 is the
**circumflex** of the apocope dialects (central, north) and is contrastive
data (`ei sol` vs `å sôl seg`).

A transcription that is **one word** (no whitespace) with **exactly one
syllable nucleus**, and that carries no `¹`/`²`, SHALL carry `¹` before it:
an existing `ˈ` becomes `¹`, and an unmarked one gains `¹` at its start. A
diphthong is one nucleus, and so is a syllabic consonant. A multi-word
transcription is never changed by this rule. This amends the rule that `ˈ`
always means "tone unknown" (`query-forms-and-spellings` QF3, D174): on a
single syllable outside the circumflex, which a source always marks, toneme 1
is the only realisation.

A **multi-word** transcription SHALL keep each word's tone and stress marks
exactly as given (D174). A leading tone mark lifted from the start of the
transcription SHALL go only to a `ˈ` in the **first** word, and SHALL never be
moved onto, or overwrite the `ˈ` of, any other word.

`POST /ipa/normalize` SHALL emit this notation.

#### Scenario: Tone marks are superscript digits
- **WHEN** nst answers `tanken`
- **THEN** the standard candidates are `²tɑːŋkən`, `¹tɑŋkən` and `²tɑŋkən`
- **AND** no candidate's `ipa` contains `'` or `"`

#### Scenario: Stress without tone
- **WHEN** kaikki answers `abroddene`, whose source marks stress but no tone
- **THEN** the candidate is `aˈbrɔdːənə`, containing `ˈ` and neither `¹` nor `²`

#### Scenario: The mark sits before the stressed syllable
- **WHEN** nst answers `sykkeltur`
- **THEN** the standard candidate is `¹sʏkːəlˌtʉːr`, with `¹` before the first
  syllable and `ˌ` before the stressed syllable of the second element

#### Scenario: A monosyllable keeps its toneme
- **WHEN** nst answers `vann`
- **THEN** the standard candidate is `¹vɑnː`, not `ˈvɑnː` and not `vɑnː`

#### Scenario: The circumflex survives
- **WHEN** nst answers `sole`
- **THEN** the central and north candidates are `²suːl` — one syllable
  carrying toneme 2

#### Scenario: No delimiters or dots
- **WHEN** any provider answers any word
- **THEN** no candidate's `ipa` contains `/`, `[`, `]` or `.`

#### Scenario: A stressed monosyllable without tone gains toneme 1
- **WHEN** `/ipa/normalize` is called with `/ˈkɑːlv/`, then with `kɑːlv`, then with `ˈhæɪ`
- **THEN** it returns `¹kɑːlv`, `¹kɑːlv`, `¹hæɪ`

#### Scenario: A polysyllable without tone is unchanged
- **WHEN** `/ipa/normalize` is called with `aˈbrɔdːənə`
- **THEN** it returns `aˈbrɔdːənə`

#### Scenario: A phrase is unchanged by the monosyllable rule
- **WHEN** `/ipa/normalize` is called with `ˈtɑː ˈfɑrʋəl`
- **THEN** neither word gains `¹` from this rule

#### Scenario: A multi-word transcription keeps each word's tone marks
- **WHEN** `/ipa/normalize` is called with `¹hus ˈbiːl`
- **THEN** it returns `¹hus ˈbiːl` — the leading `¹` is not moved to `biːl`

#### Scenario: A single word's leading tone still lands on its stress
- **WHEN** `/ipa/normalize` is called with `/¹ʋatˈnə/`
- **THEN** it returns `ʋat¹nə`

### Requirement: nst serves PoS, new words, alternatives, dialects and consonant length
The nst provider SHALL serve:
- PoS per transcription, from the NST lexicon's own PoS column;
- the 2022 new-words list;
- the `.pron` file's alternative pronunciations, as extra `standard` candidates;
- the five spoken dialect lexica, as the `east`, `southwest`, `west`, `central` and
  `north` dialects.

The standard import SHALL NOT depend on the dialect archive being present.

nst SHALL mark consonant length (`ː`) on the single consonant that follows a short
vowel with primary stress, when that consonant is followed by a vowel or the word end.
At a compound seam, it also marks the consonant when the spelling doubles it
immediately after the first stressed vowel. It SHALL NOT mark:
- retroflex segments;
- consonants after secondary-stressed or unstressed vowels;
- the consonant after a short prefix followed directly by a vowel (`sam-`).

#### Scenario: Homograph tones
- **WHEN** nst is asked for `lyse` with `pos: "verb"`
- **THEN** the first `standard` candidate's `ipa` is `²lyːsə`
- **AND** `¹lyːsə` (pos `adjektiv`) is also present

#### Scenario: New words and alternatives
- **WHEN** nst is asked for `bacheloren`
- **THEN** at least one `standard` candidate is returned
- **AND** asking for `barnet` returns both `¹bɑːɳə` and `¹bɑːrnə` in `standard`

#### Scenario: Dialect coverage
- **WHEN** nst is asked for `kjøre`
- **THEN** the first `central` candidate's `ipa` is `²çøːr`
- **AND** the first `west` candidate's `ipa` is `²çøːrɑ`

#### Scenario: Length derived, never over-marked at a prefix
- **WHEN** nst is asked for `tømmer`, `rett`, `hest` and `samarbeid`
- **THEN** their standard transcriptions are `²tœmːər` (verb first), `¹rɛtː`,
  `¹hɛst` and one with no `ː` after the `m`

### Requirement: kaikki serves entry PoS, unified tone and merged notations
The kaikki provider SHALL give each candidate the canonical PoS of the kaikki entry it
came from.

It SHALL convert tone to `¹`/`²`:
- in phonemic forms, from the `¹`/`²` digit, placed at the `ˈ` position, or before
  the first syllable when there is no `ˈ`;
- in phonetic forms, from a grave or circumflex accent on the stressed vowel.

It SHALL then remove every tone diacritic.

Phonetic and phonemic forms that normalise to an identical string SHALL be merged into
one phonetic candidate. Optional segments in parentheses SHALL be kept.

It SHALL map place tags into dialects, use `unstressed` sounds as reduced forms
for phrase assembly, and pass through no other tag or note.

It SHALL drop character, symbol and letter entries, phoneme and letter-name sounds,
and strings with unbalanced delimiters.

#### Scenario: Homograph tones by PoS
- **WHEN** kaikki is asked for `vatnet` with `pos: "substantiv"`
- **THEN** the first `standard` candidate is `¹ʋatnə` with `pos` containing `substantiv` and `notation: "phonetic"`
- **AND** `²ʋatnə` (verb) follows

#### Scenario: Place tag
- **WHEN** kaikki is asked for `grønnest`
- **THEN** an `east` candidate carries `place: "Fredrikstad"`
- **AND** no `standard` candidate is returned

### Requirement: The IPA normaliser is exposed
`POST /ipa/normalize {ipa}` SHALL return `{ipa}`, the input rewritten under the
unified notation, applying the same rules every `/ipa` provider's output goes through:
- delimiters and syllable dots removed;
- grave/circumflex tone accents turned into `¹`/`²`, and `¹`/`²` kept;
- every tone diacritic removed;
- `ˈ` kept when no tone is known.

Segments SHALL NOT change. The endpoint calls no provider and is not cached.

#### Scenario: Old kaikki values
- **WHEN** `/ipa/normalize` is called with `/¹ʋatnə/`, then with `[ˈʋâtnə̌]`
- **THEN** it returns `¹ʋatnə`, then `²ʋatnə`

#### Scenario: Already normalised
- **WHEN** it is called with `¹seː`
- **THEN** it returns `¹seː`

### Requirement: An assembled phrase carries one computed accent, chosen per dialect
This rule governs **particle verbs**. When a multi-word query is read as one
(`parse_query` finds a particle), the assembled candidate SHALL NOT
concatenate its words' citation accents: each word's own PRIMARY accent mark
SHALL be removed and exactly **one** primary mark SHALL be placed, chosen by
the candidate's dialect:

| dialect | pattern | mark |
|---|---|---|
| `standard`, `east`, `central` | *samansetjingsaksent* (compound accent) | `²` before the head's stressed syllable; every following word bare |
| `west`, `southwest`, `north` | *partikkelaksent* | head bare; `ˈ` before the particle's stressed syllable |

This is a **derived rule**, not provider data: no `/ipa` provider holds a
multiword Norwegian entry, so every phrasal verb is assembled. The dialect
split follows the lavtone/høytone division of Norwegian (Tengesdal &
Lundquist; Tengesdal, Larsson & Lundquist 2024; Kristoffersen, *The Phonology
of Norwegian*).

Secondary stress `ˌ` is **not** an accent mark for this purpose and SHALL be
preserved on every word, bearer or not: it describes the word's own internal
structure and is NOFABET-derived data (PA1).

Three cases carry **no computed accent**, and in each the words keep the
marks the provider gave them:
- a **single-word** query — there is no phrase;
- a **reflexive-only** phrase (`glede seg`): the head keeps its own lexical
  accent and the clitic is deaccented, because a reflexive verb is not a
  particle verb and no reflexive is ever the accent bearer;
- a multi-word query that is **not read as a particle verb** (`en stor bil`):
  PA3 licenses no prosody for it, so none is asserted.

When the accent-bearing word has no transcription in a dialect, that
dialect's candidate SHALL carry no computed accent and SHALL be flagged
`partial`; the mark SHALL NOT be moved to another word.

An assembled phrase's `pos` is the head's (PA4). For a query that is not a
particle verb this is the head word's part of speech, which need not be the
phrase's — such queries are outside the headword contract (PA5).

#### Scenario: Compound accent in the lavtone dialects
- **WHEN** nst is asked for `ta opp` with `pos: "verb"`
- **THEN** the standard, east and central candidates are `²tɑː ɔpː`
- **AND** each contains exactly one primary accent mark, on the first word

#### Scenario: Particle accent in the høytone dialects
- **WHEN** nst is asked for `ta opp` with `pos: "verb"`
- **THEN** the west, southwest and north candidates are `tɑː ˈɔpː`
- **AND** each contains exactly one primary accent mark, on the second word

#### Scenario: A particle verb is distinguishable from a verb with a preposition
- **WHEN** nst is asked for `ta opp`, and separately for `ta (på)`
- **THEN** the standard candidates differ: `²tɑː ɔpː` and `¹tɑː`

#### Scenario: A reflexive does not block the compound accent
- **WHEN** nst is asked for `legge seg ned` with `pos: "verb"`
- **THEN** the standard candidate is `²lɛgːə sæ͡ɪ neː`, with `sæ͡ɪ` and `neː`
  carrying no mark

### Requirement: Homographs the part of speech cannot separate are returned as they are
When a provider holds several transcriptions of one wordform that the
canonical part of speech cannot tell apart, the system SHALL return all of
them, in the provider's own order, without collapsing, dropping or annotating
them. No `lemma` request field exists, and no candidate carries `lemma` or
the provider's raw morphological features.

Callers resolve the ambiguity by querying with the **headword**, where the
homographs are different strings.

#### Scenario: Three noun transcriptions of one wordform
- **WHEN** nst is asked for `tanken`
- **THEN** three standard candidates are returned, each with
  `pos: ["substantiv"]`, and none carries `lemma` or `feats`

#### Scenario: A lemma cannot be supplied
- **WHEN** a caller posts `{"query": "tanken", "lemma": "tanke", "lang": "nb"}`
- **THEN** the response is `400` naming `lemma` as an unknown field

#### Scenario: The headword is unambiguous
- **WHEN** nst is asked for `tanke`, and separately for `tank`
- **THEN** each returns only that word's own transcriptions

#### Scenario: Secondary stress survives the phrase accent
- **WHEN** a compound word carrying `ˌ` is the head of a particle verb
- **THEN** its `ˌ` is still present in the assembled candidate

#### Scenario: A query that is not a particle verb gets no computed accent
- **WHEN** nst is asked for `en stor bil`
- **THEN** each word keeps the mark the provider gave it, and no word is
  deaccented

#### Scenario: The accent bearer is the missing word
- **WHEN** the particle has no transcription in a dialect
- **THEN** that dialect's candidate carries `partial: true` and no computed
  accent mark, and the mark is not moved onto the head
