## Context

Operator design session, 2026-12-08 (batch `shadow-smia-pronunciation`,
package *smia afterfixes /ipa*). It amends `smia-provider-unification` P1–P6
for `/ipa`. Those decisions stay in that change's design.md. Where this
design differs, this one wins.

Every claim below was either reproduced against the dev stack (`POST /ipa`,
both providers) or checked against the `nst_lexicon` / `nst_dialect` /
`kaikki_entry` / `ordbank_*` tables directly. The phonological rules are
sourced; two of them reverse what the agent first proposed, after the
operator asked for verification.

## Decisions

### PA1 — the tone marks become `¹` and `²`

| mark | meaning |
|---|---|
| `¹` | toneme 1, immediately before the stressed syllable |
| `²` | toneme 2, immediately before the stressed syllable |
| `ˈ` | stressed, **tone unknown** — the source marked stress without tone |
| `ˌ` | secondary stress |

`'` and `"` are retired. `U+00B9` / `U+00B2` are precomposed BMP characters
with universal font coverage, they are the Norwegian dictionary convention,
and they remove two real annoyances: `"` needs JSON-escaping in every payload
and `'` reads as an apostrophe.

Placement is **unchanged** — before the stressed syllable, not before the
whole word as paper dictionaries do. Our placement also carries the stress
position (`¹sʏkːəlˌtʉːr` vs `¹bɑnɑːn`), which the dictionary convention
loses.

`ˌ` is already derived correctly from NOFABET's `3` and needs no work:
`brannbil` → `¹brɑnːˌbɪːl`, `vaskemaskin` → `²vɑskəmɑˌʃɪːn`.

`POST /ipa/normalize` emits the new marks, so a caller holding pre-change IPA
can migrate it.

### PA2 — a monosyllable keeps its `¹`. NOT changed.

The agent proposed rendering a one-syllable transcription as `ˈ`, on the
grounds that Norwegian toneme is only contrastive in polysyllables. **The
operator challenged this and was right.** Recorded here because the change is
tempting and must not be made later.

Kristoffersen's account: accent 2's L tone links to the **first post-stress
syllable**. A monosyllable has none, so accent 2 cannot be realised and the
contrast neutralises *to accent 1*. Monosyllables in Norwegian and Swedish
invariably bear accent 1. NOFABET's `1` is therefore correct, not an
over-assertion.

And there is a live exception in our own data. In the **apocope dialects**
(Trøndelag, North Norwegian) a disyllabic accent-2 word that loses its ending
stays accent 2 on one syllable — the **circumflex** (tostoppa tonelag):
`ei sol` vs `å sôl seg`, `et vis` vs `å vîs`. Counted in `nst_dialect`
(`register='spoken'`, IPA with no syllable dot):

| dialect area | monosyllabic `"` | monosyllabic `'` |
|---|---:|---:|
| central | **3 158** | 18 237 |
| northern | **3 341** | 18 248 |
| eastern | 63 | 18 151 |
| western | 63 | 18 221 |
| southwestern | 63 | 18 221 |

The textbook examples are literally present: `sole` → central/north `"suːl`,
`vise` → `"vɪːs`. A monosyllable→`ˈ` rule would have flattened 6 499
circumflex forms and destroyed a genuine contrast in exactly two dialects.

`¹`/`²` render whatever the source gives, monosyllable or not.

### PA3 — an assembled phrase carries a computed phrase accent, per dialect

`nst_lexicon` and `nst_dialect` hold **zero multiword wordforms**, and
kaikki's only multiword entries with `sounds` are loanwords and names
(`a cappella`, `San Marino`, `Donald Duck`). So every Norwegian phrasal verb
is assembled by smia, and the phrase accent is entirely smia's
responsibility — there is no provider data to defer to.

Today smia concatenates citation forms: `ta opp` → `'tɑː 'ɔpː`, two primary
marks. That is not a Norwegian pattern, and `ta opp` / `ta (på)` come out
nearly identical.

The literature describes three real patterns: *samansetjingsaksent* (main
stress on the verb, `ˈgå-ut`), *partikkelaksent* with a deaccented verb
(`gå ˈut`), and double stress (`ˈgå ˈut`, when something intervenes or a part
is contrastive). The choice between the first two is **dialectal**, and the
split coincides with the lavtone/høytone division of Norwegian:

| NST dialect | tonal group | rule |
|---|---|---|
| `standard`, `east`, `central` | lavtone (Østlandet + Trøndelag) | **samansetjingsaksent** — `²` on the head, every following word deaccented |
| `west`, `southwest`, `north` | høytone (Vestlandet, Sørlandet, Nord-Norge) | **partikkelaksent** — head deaccented, `ˈ` on the particle |

Sources: Tengesdal & Lundquist, *Trykkplasseringa i latinske lånord og
partikkelverb i tre norske dialektområde* (Novus) — «I austnorsk og trøndsk
vert verb og partikkel ofte realiserte med hovudtrykk på verbet og
samansetjingsaksent», «den typiske samansetjingsaksenten, som vert realisert
med **tonelag 2** i austnorske og trøndske partikkelverb», and for Trøndelag
«trykk på partikkelen er uvanleg» (~80%); Tengesdal, Larsson & Lundquist,
*Prosodic Variation in Particle Constructions in Three Norwegian Dialect
Areas* (Maal og Minne 2024); for the west, «In Western Norwegian the main
stress falls on the particle in particle verbs, whereas prepositional objects
have main stress on the verb»; Kristoffersen, *The Phonology of Norwegian*;
SNL *tonelag* / *trøndersk* for the lavtone/høytone grouping.

Worked results:

```
ta opp      standard/east/central   ²tɑː ɔpː
            west/southwest/north     tɑː ˈɔpː
ta (på)     all                      ¹tɑː          (complement dropped, PA5;
                                                   a single word keeps the
                                                   provider's own mark)
glede seg   all                     ²gleːdə sæ͡ɪ   (reflexive-only: no phrase
                                                   accent, head keeps its own)
            central                 ²gleːd sæ͡ɪ    (apocope, NST's own form)
legge seg ned  standard             ²lɛgːə sæ͡ɪ neː
               west                  lɛgːɑ sæ͡ɪ ˈneː
```

Note the internal consistency with PA2: `ta` alone is monosyllabic and takes
`¹tɑː` (accent 1, the neutralised realisation), but `ta opp` is a disyllabic prosodic word, so toneme 2 becomes
available. The compound accent is precisely what makes the toneme appear, and
`²tɑː ɔpː` vs `¹tɑː` is the particle/preposition contrast the operator wanted
visible.

**Deliberately not modelled:** `north` is given the høytone rule rather than
"no toneme". The paper's Finnmark material lacks the tonelag distinction, but
NST's `northern` data demonstrably has one (3 341 circumflex forms, PA2), so
it is Nordland/Troms, not Finnmark.

**Deliberately not modelled:** double stress. It arises when an accented word
intervenes between verb and particle — impossible here, because `/ipa` only
ever transcribes a headword, where verb and particle are adjacent. Unstressed
pronouns between them do not block compound accent («eter nå opp», «ho
slepper meg inn»), which is why `legge seg ned` still takes it.

**Accepted imprecision:** compound accent is near-obligatory (91%) for
non-transparent particle verbs (`skjella ut`) and weaker for purely
directional ones (`køyra ut`), weakest before a PP. We cannot tell these
apart automatically; the operator's notes are predominantly the lexicalised
kind, which is the dominant case. The literature is also explicit that **no
dialect is categorical** — this is a best single rule, not a law.

### PA4 — the `pos` hint applies to the head only, and becomes the phrase's `pos`

Two defects, one rule.

Today `_pick_for_dialect` is called with the caller's hint for **every** word
of a phrase, so `glede seg` with `pos:"verb"` picks NST's verb row for `seg`
(`'seːg`, with a full long vowel) instead of the pronoun row (`'sæɪ`). And
`_assemble` never sets `pos`, so every assembled phrase answers without one
while every single-word candidate carries one.

- The request `pos` hint (and the hint `parse_query` reads from `å`) is
  applied **only to the first word**, the head. Every following word is
  picked hint-free.
- The assembled candidate's `pos` is the **head's** `pos` list, narrowed to
  the hint when one was given. Particles and complements contribute nothing.

`ta opp` + `pos:"verb"` → `pos: ["verb"]`. `/ipa` keeps the list shape
(`candidate-contract`); only `/inflections` has the scalar exception (AF2).

### PA5 — only the head and its particle are transcribed

`å`, a leading article (`en`/`ei`/`et`/`en/ei`) and a **parenthesised
complement** are all dropped from the transcription. The complement is not
rendered unstressed in parentheses as it is today — it is absent (operator:
"the (prepositions) should be ignored, I can learn it separately").

This makes one rule where there were two. Today `en bil` loses its article
only because `query_variants` retried the bare word and hit; had that missed,
the article would have come back as an unstressed `(ən)` token. Same input,
two shapes.

`parse_query` already identifies all four parts (AF5), so `/ipa` reads the
query exactly as `/inflections` does.

### PA6 — `tokens` is removed

The joined `ipa` is the answer. `tokens` duplicated it, stabbur does not use
it, and with a computed phrase accent it becomes a second thing that must be
kept consistent with the first. `partial` stays — a word with no
transcription still flags the candidate, and the gap is still visible in the
string (`…`).

### PA7 — NST part of speech is read as `split("|")[0]`

`_NST_POS` is keyed on bare tags, but ~58 000 proper-name rows carry
`PM|person|SUR`, `PM|place|GEO`, `PM|group|COM`, `PM||UNS`. The lookup misses
every one, so every proper name loses its part of speech. Reading the first
`|`-separated field fixes all subtypes at once and maps them to `egennavn`;
the subtype is discarded.

The other cause of a missing `pos` is **not** fixed: 2 640 `nst_lexicon` rows
have an empty `pos` column in NST's own data. `stillet`'s `"stɪlːət`
candidate is one of them. `pos` is omitted rather than guessed
(`candidate-contract`: omitted, never an empty list).

### PA8 — homographs that `pos` cannot separate are returned as they are

`tanken` returns three NST candidates, all `pos: ["substantiv"]`:
`²tɑːŋkən` (*tanke*, thought), `¹tɑŋkən` (*tank*), `²tɑŋkən` (feats `|||MAS`,
no number or definiteness). The raw `feats` of the first two are **identical**
(`SIN|DEF|NOM|MAS`), and `nst_lexicon` has no lemma column — part of speech is
structurally incapable of separating noun-from-noun homographs.

Ordbank *could*: `tanken` → lemma 68456 `tanke` and 68449 `tank`. Nothing
links an NST transcription row to an ordbank lemma (NST's CSV carries a
`wordform_id` the importer discards). Building that link is **out of scope**,
and no `lemma` request field is added (operator: "I don't want a lemma for an
inflected form").

All three are returned unchanged. The contract is that stabbur queries with
the **headword**, where `tanke` and `tank` are different strings and the
ambiguity never arises. Inflected-form lookup stays supported on a best-effort
basis — NST is a full-form lexicon, so `tanken`, `vannet` and `stillet` all
hit directly and never fall back to a base form — but it is not the contract.

`vannet` is already resolved correctly and stays so: `¹vɑnːə` `[substantiv]`
(the silent definite `-t`) vs `²vɑnːət` `[verb]`.

### PA9 — no compound decomposition

NST's 1 005 410 wordforms cover compounds well, with correct secondary stress
(`sykkeltur`, `brannbil`, `kaffekopp`, `sykkelverksted`, `jobbintervju` all
hit). A compound that is absent (`bokhyllestativ`) returns `[]` and is **not**
split into parts.

Deriving a compound's toneme from its elements is not reliable — `brannbil`
is `ˈ`/tone 1 and `fjellrev` is `²`/tone 2 from the same noun+noun shape — so
a decomposed answer would assert a toneme we cannot know, which is what PA2
and P4 forbid. An empty answer is honest and rare.

### PA10 — single provider, empty when it has nothing

Unchanged. `/ipa` does not merge providers and does not fall back. kaikki's
`sounds` is `[]` for `stille`, `tanke` and `tank`, so `POST /ipa
{provider:"kaikki"}` answers `{candidates: []}` for them, and stabbur chooses
what to ask next.

### PA11 — cache

Pre-change `/ipa` rows are not served, the same way IF9/AF9 did it (builder's
choice, tier 2). Every decision above changes the stored string.

## Risks / Trade-offs

- [The phrase accent is a rule, not provider data] → it is sourced, it is the
  dominant pattern in every studied area, and the alternative in place today
  is a pattern that occurs in no dialect. Recorded as a rule in the spec so a
  reader knows it is derived.
- [`north` treated as høytone] → justified by NST's own northern data having a
  live tonelag contrast, so it is not the toneless Finnmark of the study.
- [Directional particle verbs get compound accent they may not take] → the
  minority case; the operator's notes are lexicalised phrasal verbs.
- [Breaking the shape again] → stabbur's `stabbur-ipa-dialects` has not been
  built, and `hover-translate` does not call `/ipa`.
- [`¹`/`²` in stored strings] → `POST /ipa/normalize` migrates pre-change IPA,
  and the cache is invalidated anyway (PA11).
