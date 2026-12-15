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

A transcription that is **one word** (no whitespace) with **exactly one
syllable nucleus**, and that carries no `¹`/`²`, SHALL carry `¹` before it:
an existing `ˈ` becomes `¹`, and an unmarked one gains `¹` at its start. A
diphthong is one nucleus, and so is a syllabic consonant. A multi-word
transcription is never changed by this rule. This amends the rule that `ˈ`
always means "tone unknown" (`query-forms-and-spellings` QF3, D174): on a
single syllable outside the circumflex, which a source always marks, toneme 1
is the only realisation.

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
