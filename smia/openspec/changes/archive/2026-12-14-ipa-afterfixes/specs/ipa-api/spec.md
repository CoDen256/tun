# Spec Delta — ipa-api

Amends `smia-provider-unification`'s `/ipa` requirements (P1–P6) after the
operator review of 2026-12-08. Where this delta differs, it wins.

## MODIFIED Requirements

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

## ADDED Requirements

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
