## Context

This was decided with the operator in the `/tun-design` session of 2026-12-01/02,
against real provider data: the NST CSVs, the dialect lexica and the kaikki dump.
`acceptance.md` holds the falsifiable end states. This file records why each decision
was made.

## Decisions

### D1 — Six fixed dialect groups, never merged
The `/ipa` response is
`{provider, text, pos_hint?, groups: {standard: [...], east: [...], southwest: [...],
west: [...], central: [...], north: [...]}}`.
- All six keys are always present, in that order. A group the provider has no data
  for is `[]`.
- Groups are never merged, even when two are identical. The operator wants a stable
  shape that stabbur can index by its own dialect preference.
- No finer region set: no source has finer data. NST's lexica stop at these five, and
  pygmalion/CALST's 8 places all map cleanly into them.

Mapping table (applies to every provider):

| group | NST | kaikki / place tags |
|---|---|---|
| standard | main lexicon (+ newwords, alternatives) | untagged, `Standard-East-Norwegian`, `Eastern,Standard`, `standard` |
| east | `e_spoken` | `Eastern`, Oslo, Elverum, Fredrikstad |
| southwest | `sw_spoken` | Stavanger |
| west | `w_spoken` | `Western`, Bergen |
| central | `t_spoken` | Trondheim, Malm |
| north | `n_spoken` | `Northern`, Tromsø, Sandnessjøen |

- A place becomes a `place` field on the candidate, never a group.
- Non-dialect tags (`stressed`, `unstressed`, `dated`, `colloquial`, …) go to `note`.
- **Written registers are dropped.** NB's "written" lexicon means "reading bokmål aloud
  in that region". It differs from standard in only 3.7–5.2% of rows (east, central,
  north) and 22% (west, southwest; mostly un-retroflexed r). Those r-variants also
  come back through NST's alternative pronunciations.
- **`unspecified` does not exist.** An untagged candidate is `standard`.

### D2 — Candidate shape and in-group order
A candidate is `{ipa, pos: [..], notation: "phonemic"|"phonetic", place?, note?}`.
`pos` uses stabbur's canonical vocabulary (`substantiv`, `adjektiv`, `verb`,
`adverb`, `preposisjon`, `konjunksjon`, …). One IPA string carries every PoS it
serves: `"tœmːər` serves both verb and plural noun. Identical `ipa` values inside one
group are merged, and their `pos` lists are unioned.

Order inside a group, by these keys:
1. `pos_hint` ∈ `pos`
2. phonetic before phonemic (operator: phonetic transcriptions, being closer to what
   is actually heard, take priority)
3. main pronunciation before alternative pronunciations
4. region-wide before place-tagged
5. the provider's own order

There is no `best` flag. The caller takes `[0]` of the group it prefers. Alternative
pronunciations are plain extra candidates, with no flag.

### D3 — Phrase assembly lives in smia, per group
1. A whole-phrase entry from the provider is used as-is, and nothing is assembled.
2. Otherwise, in each group independently, each word takes its first candidate in
   that group under D2's order. The PoS hint applies to every word, so it lands on the
   head. The words are joined with single spaces.
3. One assembled candidate per group, never the cartesian product of the per-word
   alternatives. The per-word choices travel along as a read-only `tokens` breakdown
   `[{text, ipa}]`.
4. **The operator's parentheses convention** (stabbur practice: an optional
   preposition is written in parentheses, `se (på noe)`, while a phrasal verb is
   written bare, `gi opp`):
   - Outside parentheses, every word keeps its dictionary stress, particles included
     (`ta på` → `'tɑː 'poː`).
   - Inside parentheses, the words are rendered in parentheses and **unstressed**:
     stress and tone marks are dropped, and the provider's reduced variant is
     preferred when it lists one (`ta (på)` → `'tɑː (pɔ)`).
5. A leading `å`/`en`/`ei`/`et` is included, in its unstressed form (`å` → `ɔ`).
6. A word the provider has no entry for **in that group** makes that group's assembled
   candidate **partial**:
   - the gap is rendered `…`;
   - the candidate is flagged `partial: true`;
   - it sorts after every non-partial candidate;
   - the caller never auto-picks it.

   No fill from the provider's other groups, and none from other providers (D70
   stands).

Fixed expressions written bare (`i dag`) get dictionary stress on every word, unless
the provider holds the whole expression. The operator accepted this.

### D4 — Unified notation
- `'` = toneme 1 and `"` = toneme 2, placed before the stressed syllable. `ˌ` =
  secondary stress.
- No `/…/` or `[…]` delimiters. No syllable dots: the operator doesn't need them.
- **Deferred:** what a provider that knows stress but not tone (ipadict, wikipron)
  emits. This is settled with those providers.

### D5 — nst completeness
1. **PoS and morphology** are stored per row (they decide the toneme of homographs,
   e.g. `lyse`, `tømmer`, `kokken`) and mapped to stabbur's PoS vocabulary: `NN` →
   substantiv, `VB` → verb, `JJ` → adjektiv, `AB` → adverb, `PP` → preposisjon, `KN`
   → konjunksjon, others kept.
2. **`newwords_2022.csv`** (25,928 rows, with their `alt_transcription_*`) is
   imported into `standard`.
3. **Alternative pronunciations:** the `.pron` file's alternative column (about 211k
   rows, roughly 74% un-retroflexed r+C) is imported as extra `standard` candidates.
4. **Dialects:** the `*_spoken` lexica from `nb_uttale_leksika.zip` are imported. The
   file is disk-only (gitignored), already on the VPS and local in dev. The standard
   import SHALL NOT require it. A missing dialect zip skips only the dialect half,
   with a logged warning. This fixes P63's trap: NST had 0 rows in prod and dev.
   `bin/_check_backup_sources.py` keeps acknowledging it.
5. **Consonant length is derived from NOFABET:**
   - Rule: a short vowel carrying **primary** stress (`1`/`2`), followed by exactly one
     consonant that is then followed by a vowel or the word end, makes that consonant
     long (`ː`). At a compound seam, the rule also applies when the spelling doubles
     that consonant right after the first stressed vowel (`grillpølse`).
   - Exclusions: retroflex segments (`RT RD RN RL RS`), secondary or unstressed
     syllables, and a short prefix list followed directly by a vowel (`sam-` …;
     `samarbeid` was the one wrong over-mark pattern found).
   - Measured against kaikki's phonemic forms on 5,194 shared words: 85% exact; we
     omit a mark in 8% (allowed: under-marking is acceptable to the operator); kaikki
     writes no length at all in 6.6%; we over-mark 0.15% before the prefix guard. kaikki
     itself is inconsistent: `mann /mɑnː/` vs `sand /sɑn/`, `gull /ɡʉlː/` vs
     `full /fʉl/`.
   - The comparison ships as a test with a ceiling (see acceptance).

## Risks / Trade-offs

- **The grouped shape is ~6× larger.** Negligible: hundreds of bytes.
- **Near-identical groups:** east matches standard in about 96% of rows. How stabbur
  displays them is a stabbur concern, settled by its mockup.
- **A breaking response change.** stabbur is the only caller, and both halves ship in
  one batch build.
