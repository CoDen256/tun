## ADDED Requirements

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
- **WHEN** nst answers `se`, whose transcription is `'seː` in every dialect
- **THEN** six candidates are returned, one per dialect, each with `ipa: "'seː"`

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
- **THEN** the first `standard` candidate's `ipa` is `"tœmːər`, with `pos` containing `verb` and
  `substantiv`
- **AND** `'tœmːər` (pos `substantiv`) follows it

#### Scenario: No hint keeps every candidate
- **WHEN** the same lookup is made without `pos`
- **THEN** both transcriptions are still present among the `standard` candidates

### Requirement: Multi-word text is assembled in smia per dialect
For a multi-word `query`, the system SHALL first try the whole query against the named
provider. A whole-phrase hit is returned as the provider gives it. Otherwise, in each
group independently:
- each word SHALL take its first candidate in that group under the in-group order,
  with the PoS hint applied to every word;
- the words SHALL be joined with single spaces into exactly one assembled candidate,
  carrying a read-only `tokens` list of `{text, ipa}`.

A leading `å`/`en`/`ei`/`et` SHALL be included in its unstressed form.

Words inside parentheses in `query` SHALL be rendered inside parentheses in the IPA,
unstressed: stress and tone marks removed, and the provider's reduced variant
preferred when it lists one. Words outside parentheses SHALL keep their dictionary
stress.

A word with no entry in a group SHALL make that group's assembled candidate partial:
- the gap is rendered `…`;
- the candidate carries `partial: true`;
- it sorts after every non-partial candidate.

No word SHALL ever be filled from another group or another provider.

#### Scenario: Per-dialect assembly
- **WHEN** nst is asked for `å lyse opp` with `pos: "verb"`
- **THEN** the first standard and east candidates are `ɔ "lyːsə 'ɔp`
- **AND** the first southwest and west candidates are `ɔ "lyːsɑ 'ɔp`
- **AND** the first central and north candidates are `ɔ "lyːs 'ɔp`

#### Scenario: Phrasal verb vs optional preposition
- **WHEN** nst is asked for `ta på`, and separately for `ta (på)`
- **THEN** the standard group starts with `'tɑː 'poː` for the first
- **AND** with `'tɑː (pɔ)` for the second

#### Scenario: A word missing in a group
- **WHEN** a provider knows one word of a two-word phrase only in `standard`, and the
  other word in `east`
- **THEN** the east group's candidate has `…` in place of the missing word and
  carries `partial: true`

### Requirement: IPA notation is unified across providers
Every candidate's `ipa` SHALL use:
- `'` for toneme 1 and `"` for toneme 2, before the stressed syllable;
- `ˈ` before a stressed syllable whose toneme the provider does not give;
- `ˌ` for secondary stress;
- no `/…/` or `[…]` delimiters;
- no syllable dots.

#### Scenario: Stress without tone
- **WHEN** kaikki answers `abroddene`, whose source marks stress but no tone
- **THEN** the candidate is `aˈbrɔdːənə`, containing `ˈ` and neither `'` nor `"`

#### Scenario: No delimiters or dots
- **WHEN** any provider answers any word
- **THEN** no candidate's `ipa` contains `/`, `[`, `]` or `.`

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
- **THEN** the first `standard` candidate's `ipa` is `"lyːsə`
- **AND** `'lyːsə` (pos `adjektiv`) is also present

#### Scenario: New words and alternatives
- **WHEN** nst is asked for `bacheloren`
- **THEN** at least one `standard` candidate is returned
- **AND** asking for `barnet` returns both `'bɑːɳə` and `'bɑːrnə` in `standard`

#### Scenario: Dialect coverage
- **WHEN** nst is asked for `kjøre`
- **THEN** the first `central` candidate's `ipa` is `"çøːr`
- **AND** the first `west` candidate's `ipa` is `"çøːrɑ`

#### Scenario: Length derived, never over-marked at a prefix
- **WHEN** nst is asked for `tømmer`, `rett`, `hest` and `samarbeid`
- **THEN** their standard transcriptions are `"tœmːər` (verb first), `'rɛtː`,
  `'hɛst` and one with no `ː` after the `m`

### Requirement: kaikki serves entry PoS, unified tone and merged notations
The kaikki provider SHALL give each candidate the canonical PoS of the kaikki entry it
came from.

It SHALL convert tone to `'`/`"`:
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
- **THEN** the first `standard` candidate is `'ʋatnə` with `pos` containing `substantiv` and `notation: "phonetic"`
- **AND** `"ʋatnə` (verb) follows

#### Scenario: Place tag
- **WHEN** kaikki is asked for `grønnest`
- **THEN** an `east` candidate carries `place: "Fredrikstad"`
- **AND** no `standard` candidate is returned

### Requirement: The IPA normaliser is exposed
`POST /ipa/normalize {ipa}` SHALL return `{ipa}`, the input rewritten under the
unified notation, applying the same rules every `/ipa` provider's output goes through:
- delimiters and syllable dots removed;
- `¹`/`²` and grave/circumflex tone accents turned into `'`/`"`;
- every tone diacritic removed;
- `ˈ` kept when no tone is known.

Segments SHALL NOT change. The endpoint calls no provider and is not cached.

#### Scenario: Old kaikki values
- **WHEN** `/ipa/normalize` is called with `/¹ʋatnə/`, then with `[ˈʋâtnə̌]`
- **THEN** it returns `'ʋatnə`, then `"ʋatnə`

#### Scenario: Already normalised
- **WHEN** it is called with `'seː`
- **THEN** it returns `'seː`

## MODIFIED Requirements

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

## REMOVED Requirements

### Requirement: Pronunciation lookup returns multiple variety candidates
**Reason**: Replaced by six fixed dialects. The `/`-joined `variety` string and
the `mode` discriminator are gone.
**Migration**: Read each candidate's `dialect` field instead of `candidates[].variety`,
and group by it in the client if the UI needs dialect sections.

### Requirement: Multi-word input is tried as a phrase before being split
**Reason**: Superseded by "Multi-word text is assembled in smia per dialect".
**Migration**: None for callers; the phrase-first attempt is kept inside the new
requirement.

### Requirement: Per-word responses report one token entry per token, including gaps
**Reason**: smia now assembles phrases itself. There is no `per_word` mode.
**Migration**: Use the assembled candidate and its read-only `tokens`.

### Requirement: The assembled `joined` string is present only when it requires no choice
**Reason**: smia now makes the per-word choice (in-group order with the PoS hint),
and partial assemblies are flagged rather than withheld.
**Migration**: Use the dialect's first non-partial candidate.

### Requirement: The split stays within the named provider
**Reason**: Superseded by "Multi-word text is assembled in smia per dialect",
which keeps the same no-cross-provider rule and also forbids filling from another
dialect.
**Migration**: None.

### Requirement: lexin pronunciation provider
**Reason**: LEXIN's `utt` is a learner respelling, not IPA, and it is per lemma, so it
is wrong for every inflected form (`lyset` → `ly:s`). Dropped from `/ipa` (operator,
2026-12-02).
**Migration**: Use `nst` or `kaikki`. lexin remains a `/translations` and `/examples`
provider.
