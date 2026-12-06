# Design — smia-provider-unification

> Living document during the design session; sections are appended as the
> operator locks in each type/provider.

## Context

See proposal.md — Why. Measurements below are from the full kaikki dump
(`providers/kaikii/nb.jsonl`, 79,403 entries) and live dev answers,
2026-12-01.

## Goals / Non-Goals

**Goals:** one candidate shape per kind; provider quirks repaired inside smia;
PoS as data; smia names a best pick.

**Non-Goals:** fan-out or fallback across providers (D70 stands — the caller
still names exactly one provider); smia filtering by PoS; stabbur storing any
display-only field.

## Decisions — cross-type (operator, 2026-12-01)

- **X1 — Unified shape + best pick.** ***Amended 2026-12-02 (operator, IPA walk): order-only. No kind carries `best`; smia's order is the priority and the caller takes the first suitable candidate. The best-pick half below is superseded; the unified shape stands.*** Chosen over "shape only" (stabbur keeps
  guessing) and "smia runs all of Prefill" (reverses D70, smia would need the
  operator's provider order). `best: true` on at most one candidate; stabbur's
  Prefill takes the best candidate of each provider it walks. **Exception:
  `/examples` carries no `best`** (E4) — stabbur picks per type there.
- **X2 — Structured `pos`, Norwegian canonical vocabulary.** *(Amended 2026-12-02: `/ipa` carries a list, because one merged transcription can serve several parts of speech.)* ***Amended 2026-12-02 (operator, inflections walk, IF8): the vocabulary is the full Norwegian set, identical in smia and stabbur — the six below plus `subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn`, `tallord`, `uttrykk`. kaikki `pron`/`det`/`intj`/`name`/`num`/`phrase` now map onto these and DO carry `pos`; only the junk classes (`prefix`, `suffix`, `symbol`, `character`) are dropped. The "outside the six → no pos" rule below is superseded.*** Replaces the
  `[noun] phrase` tag stabbur regex-parses. Source PoS outside the six
  canonical values (kaikki `name`, `pron`, `det`, `num`, `intj`, `prefix`,
  `suffix`, `phrase`…) yields no `pos` on output — but such an entry still
  *has* a known PoS for ranking, so under a hint it ranks as **wrong PoS**,
  not "no PoS".
- **X3 — `pos` hint orders, never filters.** Amends smia/CLAUDE.md's "Part of
  speech is an ordering signal, never a filter": the *ordering* moves from the
  caller into smia; the never-a-filter half is unchanged. Candidate counts are
  identical with and without the hint.

## Decisions — /examples

- **E1 — `text` → `example`** for every `/examples` provider (operator
  naming). The normaliser and dedup operate on `example`.
- **E2 — Display-only metadata.** ~~`translation?`~~ `translations?`, `pos?`,
  `sense?`, `type`, `expression_examples?`, `audio?`. stabbur stores only
  `example`. Fields a provider cannot fill are omitted, never placeholders.
  *Amended 2026-12-02 (operator, dict.cc walk): the single English
  `translation` string becomes `translations: {en?, de?}` for every provider
  — dict.cc brings both languages and stabbur stores translations per
  language, so a mixed string would force stabbur to guess. Same-sense texts
  within one language are joined with `/` (no spaces), the separator
  `/translations` already uses. kaikki and tatoeba fill only `en`. stabbur
  displays the languages as one `/`-joined line (en first). `audio: true`
  (dictcc_api only, DC6) marks a human Norwegian recording reachable through
  `/tts`.*
- **E3 — One type vocabulary for every examples provider** (operator,
  2026-12-02). Every candidate carries exactly one `type`:

  | type | meaning | kaikki | ordbokene | lexin | tatoeba / leipzig |
  |---|---|---|---|---|---|
  | `expression` | fixed expression / idiom; `sense` = its meaning | — | sub-articles | `idi` *(to be walked)* | — |
  | `example` | short lexicographer example, incl. the word used as another PoS (`brukt som adverb:` → `pos: adverb`) | `type: example` + untyped | definition examples | `eks` *(to be walked)* | — |
  | `quotation` | citation from literature/press | `type: quotation` | — | — | — |
  | `sentence` | real corpus sentence | — | — | — | every hit *(to be walked)* |

  A separate `usage` type was considered and rejected: a PoS-switch example
  is `type: example` with its own `pos`.

  *Added 2026-12-02:* `dictcc_api` (DC1–DC8) emits only `expression`.
- **E4 — No `best` on `/examples`.** stabbur picks the first N of each type
  in smia's order, walking providers in the operator's order, with per-type
  on/off and count in its settings (stabbur change, mockup pending). smia's
  job is ranking *within* each type.

- **E5 — `limit` bounds non-expression candidates.** Every provider ranks
  `expression` candidates first, so a `limit` of 3–5 could be filled by
  expressions alone and leave stabbur's per-provider "other examples" count
  unfillable. `limit` therefore counts only non-expression candidates;
  expressions are returned in full, capped at 10 per response. (Derived
  2026-12-02 while capturing stabbur-examples-types S8; **confirmed by the
  operator** the same day: "keep it".)

### kaikki (locked 2026-12-01)

What the raw data holds per example (9,861 total): `text`; `english` /
`translation` (identical, 9,306 = 94%); `type` (`quotation` 5,783, `example`
2,836, none 1,242); `ref` (citation); `bold_text_offsets`; rarely
`literal_meaning`, `tags`. Per sense: English `glosses`. Per entry: `pos`.
Today smia returns only `text`, exact headword match only (`mannen` → `[]`).

- **K1 — Two sources, own list first.**
  - *Own list*: examples kaikki files under the entries of the queried word's
    lemma(s) — the query resolved through Ordbank (and kaikki's own `forms`)
    so `menn`/`mannen` reach `mann`'s examples.
  - *Full-text*: every kaikki example text, searched with the same Ordbank
    form expansion the corpus providers use (`_form_expansion`). Full-text
    hits carry **no** `pos`. An example found by both is kept once, as an
    own-list hit.
- **K2 — Ranking.** "Form match" = the example contains the exact queried
  surface form (word-boundary, case-insensitive, after `query_variants`
  strips `å`/articles). With a hint:

  | tier | PoS | form |
  |---|---|---|
  | 1 | match | match |
  | 2 | match | other form |
  | 3 | none (full-text) | match |
  | 4 | none (full-text) | other form |
  | 5 | wrong | match |
  | 6 | wrong | other form |
  | 7 | **every `type: quotation`**, ordered by tiers 1→6 among themselves |

  Without a hint, PoS is ignored: own-list form-match, own-list other form,
  full-text form-match, full-text other form, then quotations. Within a tier,
  source order. Untyped source examples rank, and are emitted, as
  `type: example`.
- **K3 — Source repair (exact rules).**
  - *Swapped fields* (18): no `translation`, `ref` present and not starting
    with a year/`c.`, and `ref` ends in `(Source)` → `example` = `ref` with
    the trailing parenthetical removed, `translation` = original `text`.
    (`buss`, `få`×2, `angre`, `helvete`, `afar`…)
  - *Inline translation* (5): `text` contains ` — ` and no `translation` →
    split; left = example, right = translation (`enpuklet kamel — dromedary`).
  - *Citations* (63): text containing `http` or `→ISBN` → dropped.
  - *Morphology* (existing): `→` / ` + ` lines and single tokens → dropped.
- **K4 — English text (heuristic, last).** After K3, drop an example whose
  count of unambiguous English function words (`the, and, you, is, are, of,
  that, was, with, would, will, shall, have, has, this, what`…) exceeds its
  count of Norwegian ones. Words ambiguous between the languages (`to`, `i`,
  `a`, `for`, `in`, `on`, `man`) are not counted. Only K4 is heuristic.
- **K5 — Output.** `{example, translations?, pos?, sense?, type: example |
  quotation}`; `sense` = the sense's English gloss(es) joined `; ` (display
  only, operator chose to show it); `translations.en` = kaikki's English
  (E2 amended).
- ~~K6 — Best pick = first candidate~~ — **withdrawn 2026-12-02 by E4**.

### ordbokene (locked 2026-12-02)

Live ord.uib.no: `/api/articles?w=<q>&dict=bm|nn` returns ids of every article
whose lemma **or any inflected form** matches (ordbokene resolves inflection
itself: `stilte` → both `stille` verbs, `mannen`/`menn` → `mann`); each
article is `/bm/article/<id>.json`. Measured on 105 articles (`stille` and ~50
common adjectives/adverbs). Today smia returns `{text, sense}` with `sense`
often a raw `$`, a usage note as sense, no PoS, sub-articles never walked.

- **O1 — PoS per article.** `lemmas[].paradigm_info[].tags[0]`: `VERB`→verb,
  `NOUN`→substantiv, `ADJ`→adjektiv, `ADV`→adverb, `PREP`→preposisjon,
  `CCONJ`/`SCONJ`→konjunksjon; anything else → no `pos` (ranks as wrong PoS
  under a hint, X2).
- **O2 — Sense.** `sense` = **all** explanations of the definition the example
  sits in, joined `; `, whitespace collapsed. `$` placeholders in an
  explanation are resolved from its `items[]`: `article_ref` → the linked
  lemma's text (a *linked lemma* is ordbokene's "see that word" reference —
  `"$, $"` with refs to `stanse`, `stagge` → `stanse, stagge`); `entity` →
  its expansion (`adv` → adverb, `s_subst` → substantiv, others by a small
  table, unknown → the id). An explanation that is only `$` with no
  resolvable item is dropped rather than emitted as `$`.
- **O3 — PoS-switch notes.** An explanation ending in `:` that names a part
  of speech — `brukt som adverb:`, `brukt som substantiv:`, `brukt som
  adjektiv:`, `brukt som $:` / `brukt $:` with an `entity` item resolving to a
  PoS — is **not** sense text: the examples of that definition (and its
  nested definitions) get that `pos`, `type: example`, and `sense` = the
  enclosing definition's sense. Found on 105 articles: `brukt som adverb:` 31,
  `brukt som $:` 18, `brukt $:` 9, `brukt som substantiv:` 2. Other `…:` notes
  (`brukt i tiltale:`, `om gradvis opphør av noe:`) stay in `sense`, colon
  dropped.
- **O4 — Examples.** `example.quote.content` with `$` filled in order from
  `quote.items[].text`; mismatch in count → skipped (unchanged rule). The
  items' texts are the **exact inflected form** used, so form match (K2) is
  read from them, not guessed; an example with no items (form written out)
  falls back to K2's word-boundary match. Whitespace collapsed before the
  sentence normaliser.
- **O5 — Expressions.** Each `sub_article` (walked from any depth) yields
  **one** candidate: `example` = the sub-article's lemma (`gå stille i
  dørene` → normalised `Gå stille i dørene.`), `sense` = its explanations per
  O2, `pos` = the parent article's, `type: expression`, and display-only
  `expression_examples: [string]` = the sub-article's own examples (O4,
  normalised), possibly empty. Those examples are **not** separate
  candidates. stabbur uses `expression_examples` to prefill a new note
  (operator: "create a note from the given expression … text = expression,
  example = examples of that expression").
- **O6 — Order.** (1) every `expression`: articles whose PoS matches the hint
  first, otherwise article/dictionary order; then (2) every `example` by
  K2's tiers 1, 2, 5, 6 (tiers 3/4 cannot occur — every ordbokene example has
  an article PoS; there are no quotations). Without a hint: expressions, then
  examples with exact-form match, then the rest. Within a tier, dictionary
  order. Operator: "expressions are much more valuable than
  examples/quotations".
- **O7 — Ignored.** `etymology`, `attest`, `relation`/`rhetoric`/`grammar`
  items. No translation (monolingual dictionary).

### lexin (locked 2026-12-02)

Live LEXIN findwords (`selectLang=bokmål`): flat rows `{id, sub_id, type,
text}`, grouped by `id` into entries; field prefixes `E-`/`N-` are the same
field, `N-` filling an empty `E-`. `stille` returns 10 entries: two `stille`
adjectives, three `stille` verbs (`kom` `pol-1..3`), the phrasal verbs
`stille opp`, `stille opp (for)`, `stille inn`, `stille ut`
(`verb_no_partisipp`), and the compound `fram~stille`. Today smia returns
`{text, sense}` per `eks` from every entry, no PoS, idioms ignored.

- **L1 — Entry filter (reverses the examples-api rule "entries LEXIN returns
  because they merely contain the query SHALL NOT be filtered out").** An
  entry contributes only if its headword — `~` removed, parenthesised parts
  dropped (`stille opp (for)` → `stille opp`), compared after
  `query_variants` — equals the query, or the query is one of the entry's
  `mor` forms (`stilte` → the `stille` verbs). Phrasal verbs and compounds
  are therefore dropped for `stille` and found when queried themselves.
  Operator: "stille opp is a different verb". ordbokene sub-articles are
  unaffected — the dictionary files them under the lemma (O5).
- **L2 — PoS.** `kat`: `verb`/`verb_no_partisipp` → verb, `substantiv`,
  `adjektiv`, `adverb`, `preposisjon` 1:1, `konjunksjon`/`subjunksjon` →
  konjunksjon; others → none (wrong PoS under a hint, X2). The `grm` note
  `brukes også som adverb` is ignored: entry-level, it does not say which
  examples are adverbial.
- **L3 — Examples.** Each `eks` → `type: example`, `sense` = the entry's
  `def` (N- over empty E-), `pos` = the entry's.
- **L4 — Idioms.** Each `idi` → `type: expression`; `example` = the text
  before the **final** balanced parenthesised group, `sense` = that group's
  content (`stille seg (tvilende) (være (tvilende))` → `Stille seg
  (tvilende).` / `være (tvilende)`; `ti stille! (vær stille!)` → `Ti stille!`
  / `vær stille!`); no trailing group → no `sense`. `pos` = the entry's. No
  `expression_examples` (LEXIN has none per idiom).
- **L5 — Order.** As O6: expressions first (hint-matching entries first,
  otherwise LEXIN order), then examples by tiers 1/2/5/6, exact form by
  word-boundary match.
- **L6 — Not used.** `sms`, `utt`, `kom`, `alt`, `grm` (and `mor` beyond L1
  matching). No translation: the English dictionary would need a second call
  paired by entry id, unverified — operator declined; kaikki supplies
  translated examples.

### tatoeba (locked 2026-12-02)

Today only `nob_sentences.tsv` (id · lang · text, 18,898 rows) is imported;
candidates are `{text, source}` with no translation. Tatoeba's own exports
for the same sentence ids (checked 2026-12-02): `nob-eng_links` +
`eng_sentences` — English for **14,230 (75%)**, 818 with several versions;
`nob_tags` — 3,956 tagged (`@needs native check` 1,968, `OK` 1,579,
`@change` 236, `@check` 108, `idiom` 16, `proverb` 10, topics…);
`sentences_with_audio` — **0** Norwegian sentences; detailed export —
authors/dates only.

- **T1 — Translation.** Import the nob→eng links and the linked English
  sentences; `translations.en` = every linked English version joined `/` in
  link order (`You're right./You are right.`). *(Amended 2026-12-02 with E2:
  was a ` / `-joined `translation`.)*
- **T2 — Type.** Tag `idiom` or `proverb` → `type: expression` (no `sense`);
  everything else `type: sentence`.
- **T3 — Tags otherwise ignored**, including `@needs native check` (operator:
  treat like any other sentence). Author/dates not imported.
- **T4 — No PoS.** The hint has no effect on tatoeba.
- **T5 — Order.** Expressions first; within each type, exact queried form
  before other Ordbank forms (kaikki's tiers 3/4); within that, the existing
  corpus length/quality ranking and stable hash tie-break.
- **Spec note.** The corpus-ranking requirement's "dictionary providers
  return source order" is amended now: dictionary providers keep source order
  *within a tier* (K2/O6/L5).

### leipzig (locked 2026-12-02)

Three 1M archives (`web_2020`, `news_2013`, `wikipedia_2014`); only
`*-sentences.txt` is imported today; 0 rows in dev. The official 10K samples
(same format) were inspected 2026-12-02. Each archive also ships `sources` +
`inv_so` (URL + date per sentence), `words` (frequencies), `co_n` (adjacent
collocations with significance), `co_s` (sentence co-occurrence), `inv_w`.
No translation, PoS or audio. Junk per 10K: news `Foto:`/`Illustrasjon:`
captions 514 (5%), bylines `Av X Y` 90, `Kopier lenkeadresse` 42,
`dd month yyyy hh:mm` prefixes 18, boilerplate 67; headline/caption glued to
the sentence without a full stop evades the existing two-sentence check.

- **Z1 — Sentences.** `type: sentence`, `source` = corpus name (operator: no
  URL/date), no `pos`, no `translation`. Inflections match through Ordbank
  expansion (unchanged, confirmed live via tatoeba on the same code path:
  `mann` → `mannen`, `menn`); order is **exact queried form first**, other
  inflections after (operator: "match the different inflections, but rank
  them lower"), then the existing length/quality ranking + hash tie-break.
- **Z2 — New rejection rules** (applied to both corpus providers' leipzig
  rows; the builder may apply them to tatoeba too, harmlessly): text
  containing `Foto:`, `Illustrasjon:`, `Arkivfoto:`, `Kopier lenkeadresse`;
  a byline `Av <Capitalised> <Capitalised>` not at the sentence start; a
  leading `dd month yyyy hh:mm` stamp; boilerplate words `cookies`, `klikk
  her`, `les mer`, `logg inn`, `handlekurv`.
- **Z3 — Collocations as expressions** (operator choice over "boost
  sentences" and "not used"). Import `co_n` from all three corpora. Pairs are
  adjacent words, either order, where one is **any Ordbank form** of the
  query and the partner is not punctuation, `å`, `og`/`at`/`som`, an
  article/determiner (`en et ei den det de`), a subject pronoun, or an
  auxiliary (`er var har ble`) — particles, prepositions, `seg` and content
  words stay (`stille opp`, `stille seg`, `stille med`, `stille spørsmål`,
  `krav om`, `krav til` survive; `å stille`, `har krav`, `krav .` do not).
  Each kept pair → `type: expression`, `example` = the pair in corpus order,
  no `sense`, `expression_examples` = up to 3 corpus sentences containing
  that exact pair (corpus-ranked). At most **5** per lookup: pairs with the
  exact queried form first, then by significance. Merging scores across the
  three corpora and the min count/significance cut-off are **builder's
  judgment** (tier-2).
- **Z4 — Order.** Expressions (Z3), then sentences (Z1).
- **Not used.** `sources`/`inv_so`, `words`, `co_s`, `inv_w`.

### dict.cc — `dictcc_api` (locked 2026-12-02, operator addition)

A sixth `/examples` provider, the operator's own addition to the package:
dict.cc's multi-word entries for the queried word, as expressions. Same
`app_translations.php` call as the `dictcc_api` translations/tts adapters
(one dataset, several query paths). Raw data checked live for `stille`,
`hus`, `gå`, `rett` on 2026-12-02.

**What dict.cc offers.** The app response has no "2 Words: others" heading;
each entry carries `sort_num` = word count × 10 + section code (`2` others —
`entry_type` `''`, `adj` or `adv`; `4` verbs; `6` nouns), which is exactly
how the website groups "N Words: verbs/nouns/others". 1-word entries
(`12`/`14`/`16`) are the headword itself. `stille`: 36 multi-word entries
across DENO + ENNO (≈28 distinct Norwegian phrases), 24 with a human
Norwegian recording (`ajax_get_audiorecordings`, `lid81`). English exists
only via ENNO, German only via DENO; many verb phrases are DE-only. dict.cc
does not resolve inflection (`stilte`, `stiller` → 0 entries). Brackets in
the Norwegian field: labels (`[idiom]` 33×, `[uform.]` 24×, `[fig.]` 12×,
`[vulg.]`, `[uvanl.]`, `[uttrykk]`, `[også fig.]`, `[best. f.]`), Norwegian
meaning glosses (`[mislykkes]`, `[dø]`, `[for å bli henrettet]`,
`[komme fra]`) and gender marks (`{n}`, `{m}`).

- **DC1 — Source.** Resolve the query to its lemma(s) through Ordbank (as
  kaikki K1; `stilte` → `stille`), then query dict.cc with `dir=2` on DENO
  and ENNO (`_LANG_SELF_LOOKUP_PAIRS["nb"]`). Keep entries with
  `sort_num ≥ 20` (two or more words); drop the 1-word headword entries.
  `lang` other than `nb` → no candidates.
- **DC2 — Type.** Every candidate is `type: expression` (operator). No
  `expression_examples` (dict.cc has none).
- **DC3 — PoS.** From `entry_type`: `verb` → verb, `noun` → substantiv,
  `adj` → adjektiv, `adv` → adverb; empty ("others") → no `pos`; a
  multi-value type (`adj adv`) takes its first value.
- **DC4 — Example and sense.** `example` = the Norwegian field with every
  `[…]` and `{…}` removed and whitespace collapsed; `å` and slash
  alternatives (`lufta / luften`) stay; then the shared sentence normaliser.
  Bracketed **Norwegian meaning glosses** become `sense`, joined `; `.
  **Labels** (dict.cc's register/usage abbreviations: `idiom`, `uform.`,
  `fig.`, `også fig.`, `vulg.`, `uvanl.`, `uttrykk`, grammar notes such as
  `best. f.`) and gender marks are dropped (operator: glosses → sense,
  labels dropped). The label list is taken from dict.cc's abbreviation list
  — **builder's judgment** (tier-2) for its exact contents; anything in
  brackets not on it is a gloss.
- **DC5 — Merge and translations.** Entries whose cleaned `example` is
  identical (across both pairs and across entries) are one candidate.
  `translations.en` = the ENNO English texts, `translations.de` = the DENO
  German texts, each joined `/` in dict.cc order, duplicates removed (E2).
  Glosses of merged entries are unioned into `sense`; `pos` is the first
  entry's.
- **DC6 — Audio flag.** `audio: true` when any merged entry has a human
  Norwegian recording, read from one batched `ajax_get_audiorecordings` call
  per pair — no audio is downloaded during `/examples` (operator: flag on
  the row, recordings fetched only when the note is created). stabbur gets
  the recordings with `POST /tts {text: <the expression as dict.cc wrote
  it, e.g. "å stille om">, provider: "dictcc_api"}`; **constraint carried
  into the TTS walk:** `/tts dictcc_api` returns the recordings of entries
  whose Norwegian phrase equals the requested text before any others (DC08).
- **DC7 — Order.** With a `pos` hint, candidates of that PoS first (never
  filtering); then fewer words first (`sort_num`), then dict.cc's own order,
  DENO before ENNO. `limit` does not bound them (E5); the expression cap of
  10 applies.
- **DC8 — Not used.** `vt_usage`, `subj_ids` (subject areas), the
  inflection tables, the 1-word entries.

### Inflected queries across all five providers (operator question, 2026-12-02)

After this change every examples provider answers an inflected query:
kaikki via lemma resolution + full-text (K1, new); ordbokene's API resolves
inflection itself (verified `stilte`, `mannen`, `menn`); lexin's search
resolves it too (verified `stilte`→`stille`, `mannen`/`menn`→`mann`,
`huset`→`hus`/`huse`, `bøker`→`bok`) and L1 filters its noise (compounds,
entries only mentioning the form); tatoeba and leipzig via Ordbank
expansion, exact form ranked first (T5, Z1); dictcc_api via Ordbank lemma
resolution before calling dict.cc (DC1 — dict.cc itself matches no
inflected form).

## Risks / Trade-offs

- [dictcc_api /examples is a live, undocumented API (bot detection, schema
  drift)] → same exposure as the existing translations/tts adapters; one
  `app_translations` call per pair plus one recordings call, no audio
  download; lookup-cache absorbs repeats. A failing pair is skipped as in
  `/tts`; both failing raises.

- [Lemma resolution over-expands, e.g. D137's `fort`/`for`] → own-list
  lookup uses the same Ordbank grouping already accepted for corpus search;
  ranking keeps exact-form hits first.
- [English heuristic false positive/negative] → it runs last, after the exact
  rules, and counts only unambiguous words.
- [`text` rename breaks a cached caller] → the rename is applied at the
  response boundary (cache keeps raw provider payloads, like the normaliser);
  stabbur's change lands in the same build.

## Migration Plan

No stabbur data migration. **The `/examples` lookup-cache rows written before
this change must not be served**: their payloads lack `type`/`pos` and the new
ranking (kaikki and ordbokene shaping now happens in the adapters, not only at
the response boundary). The builder invalidates them (tier-2 choice: purge
`kind='examples'` rows in a migration, or version the cache key) and records
the one-time step in OPERATOR-CHECKLIST. The kaikki full-text index is derived
from the dump by the existing import path.

## Decisions — /ipa (operator, 2026-12-01/02)

Decided against real provider data: the NST CSVs, the dialect lexica and the kaikki
dump. Type-wide rules P1–P4 apply to every `/ipa` provider; P5 is nst. Still to be
walked: kaikki, wikipron, ipadict, ordbokene, lexin, and P4's tone-unknown symbol.


#### P1 — Six fixed dialect groups, never merged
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
- Non-dialect tags are not passed through. There is no `note` field: the operator
  declined it, 2026-12-02. `unstressed` marks the reduced form used by P3; the others
  are dropped.
- **Written registers are dropped.** NB's "written" lexicon means "reading bokmål aloud
  in that region". It differs from standard in only 3.7–5.2% of rows (east, central,
  north) and 22% (west, southwest; mostly un-retroflexed r). Those r-variants also
  come back through NST's alternative pronunciations.
- **`unspecified` does not exist.** An untagged candidate is `standard`.

#### P2 — Candidate shape and in-group order
A candidate is `{ipa, pos: [..], notation: "phonemic"|"phonetic", place?}`.
`pos` uses the candidate-contract's six canonical values. A source PoS outside them
is omitted from the list but still counts as a *wrong* PoS for ordering (X2). One IPA string carries every PoS it
serves: `"tœmːər` serves both verb and plural noun. Identical `ipa` values inside one
group are merged, and their `pos` lists are unioned.

Order inside a group, by these keys:
1. `pos_hint` ∈ `pos`
2. phonetic before phonemic (operator: phonetic transcriptions, being closer to what
   is actually heard, take priority)
3. main pronunciation before alternative pronunciations
4. region-wide before place-tagged
5. the provider's own order

**No `best` flag** (operator, 2026-12-02: "no best needed, the order is what
defines the priority"). This led to amending X1 to order-only for every kind. The caller takes `[0]` of the group it prefers. Alternative
pronunciations are plain extra candidates, with no flag.

#### P3 — Phrase assembly lives in smia, per group
1. A whole-phrase entry from the provider is used as-is, and nothing is assembled.
2. Otherwise, in each group independently, each word takes its first candidate in
   that group under P2's order. The PoS hint applies to every word, so it lands on the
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

#### P4 — Unified notation
- `'` = toneme 1 and `"` = toneme 2, placed before the stressed syllable. `ˌ` =
  secondary stress.
- No `/…/` or `[…]` delimiters. No syllable dots: the operator doesn't need them.
- **`ˈ` = stressed, tone unknown** (operator, 2026-12-02, option (a)). A provider
  that marks stress without tone keeps `ˈ`, so the notation has three primary marks:
  `'`, `"` and `ˈ`. It never asserts a tone the source didn't give. This affects
  kaikki: 8,316 of its 15,591 strings have `ˈ` and no tone. Rejected options: mapping
  to `'` (wrong for every tone-2 word) and dropping the mark (loses the stress
  position).

#### P5 — nst completeness
1. **PoS and morphology** are stored per row (they decide the toneme of homographs,
   e.g. `lyse`, `tømmer`, `kokken`) and mapped to stabbur's PoS vocabulary: `NN` →
   substantiv, `VB` → verb, `JJ` → adjektiv, `AB` → adverb, `PP` → preposisjon, `KN`
   → konjunksjon. Others are omitted from `pos` (X2).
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


#### P6 — kaikki (locked 2026-12-02)
The raw data, `kaikki_entry.sounds[]`:
- 10,533 of 79,403 entries carry IPA. `forms[]` never do.
- 11,396 phonemic `/…/` and 4,195 phonetic `[…]` strings.

Today smia drops the entry PoS, the tags and the notes.
1. **PoS** comes from the entry's `pos` (X2 mapping). Homographs then order by hint:
   `vatnet` is noun `'ʋatnə` and verb `"ʋatnə`; `laget` is verb `lɑːɡət` and noun
   `lɑːɡə`.
2. **Tone.** In a phonemic form, a `¹`/`²` digit becomes `'`/`"`, placed at the `ˈ`
   position, or before the first syllable when there is no `ˈ`. In a phonetic form, a
   grave `̀` on the stressed vowel means tone 1 and a circumflex `̂` means tone 2.
   Every tone diacritic (`̀ ̂ ̌ ́`) is then removed. `ˈ` alone (tone unknown) waits
   for P4.
3. **Phonetic and phonemic forms that normalise to the same string merge** into one
   candidate with `notation: "phonetic"`: `[ˈʋàtnə̌]` and `/¹ʋatnə/` both become
   `'ʋatnə`. Narrow segments (`ɾ`, `r̥`, `ʰ`) are kept, so different strings stay
   separate (`huldre`: `'hʉldɾə` phonetic, `'hʉldrə` phonemic).
4. **Optional segments** such as `(ə)` and `(d)` are kept as they are, in
   parentheses. The operator accepts that this clashes with P3's parenthesised
   prepositions.
5. **Tags:**
   - Place tags (Fredrikstad, Oslo, Stavanger, …) map to their region with `place`
     (P1).
   - `unstressed` marks the reduced form P3 uses (`den` → `dən`, the particle `å` →
     `ɔ`).
   - kaikki's free-text `note` ("from karate", "windsock noun") is **not** passed
     through.
6. **Dropped entirely:**
   - entries of pos `character`, `symbol` or `letter`, and phoneme/letter-name sounds;
   - IPA strings with unbalanced delimiters (the source split a proverb on its comma).

#### P7 — wikipron is dropped (operator, 2026-12-02)
wikipron scrapes the same Wiktionary pronunciation sections kaikki carries, from an
older snapshot, keeping only the segments. Of its 2,726 words:
- 2,723 are in kaikki, 96% of them with an identical transcription;
- the rest differ because wikipron lost stress (no `ˈ` anywhere in the file) and
  usually the tone digit, expanded optional segments into separate rows, or kept an
  older revision;
- only 3 words are wikipron-only (`i`, `sving`, `tynn`), and NST has all three.

The provider registration, `import_wikipron`, the `wikipron_entry` table and its tests
are removed. The `deu_`/`eng_` files in `providers/wikipron/` were never used by
`/ipa`. Whether they are deleted is left to the builder (tier 2); the default is to
keep them, untouched.

#### P8 — ipadict is dropped completely (operator, 2026-12-02)
ipa-dict/nb (`providers/open-dict/nb.txt`, 10,171 lines) has:
- phonemic transcriptions with `ˈ` only: no tone anywhere, no stress on monosyllables;
- no PoS and no dialect;
- 199 phrases whose word boundaries are mostly collapsed (`ˈbeːnuːənʊmnuːə`);
- known errors (`begegnen` is German, `appelere` is misspelt, wrong stress in
  `bidra` and `besøke noen`).

8,876 of its words (87%) are in NST. The 1,290 it alone holds are mostly
comparatives, superlatives and compounds.

Removed: the provider registration, `import_ipadict`, the `ipa_dict_entry` table, its
tests and `providers/open-dict/nb.txt`. **Kept for now:** `providers/open-dict/mp3/`.
Its 829 audio files are used by nothing today and are raised in the `/tts` round.

#### P9 — ordbokene is dropped from /ipa (operator, 2026-12-02)
Bokmålsordboka fills `pronunciation` only where the spelling misleads: loanwords and
irregular stress (`sjanˊger`, `resturanˊg`, `sjeniˊ`). It is a Norwegian respelling,
not IPA. `ˊ` follows the stressed syllable, and `( )` marks optional letters. It has
no tone, and it is empty for regular and inflected words (`garasje`, `lyset`).

Converting it would need a grapheme-to-phoneme engine (excluded by D70). NST already
carries real IPA for those loanwords. Only the `/ipa` registration goes; ordbokene
remains an `/examples` provider.

#### P10 — lexin is dropped from /ipa (operator, 2026-12-02)
LEXIN's `utt` is a learner respelling (`gar'a:sje`, `sji:`, `sjen.i:`), not IPA, with
no tone. It is stored once per entry, so an inflected form gets its lemma's
pronunciation (`lyset` → `ly:s`, `gutten` → `gut`). Only the `/ipa` registration
goes; lexin remains a `/translations` and `/examples` provider.

**The `/ipa` provider set is now `nst` and `kaikki`.**

### /ipa risks
- **The grouped shape is ~6× larger.** Negligible: hundreds of bytes.
- **Near-identical groups:** east matches standard in about 96% of rows. How stabbur
  displays them is a stabbur concern, settled by its mockup.
- **A breaking response change.** stabbur is the only caller, and both halves ship in
  one batch build.

## Decisions — /inflections (operator, 2026-12-02)

Walked provider by provider against the real data: ordbank's raw paradigm rows,
the kaikki dump, and dict.cc's live inflection tables. Words examined: `kaste`,
`liten`, `bok`, `fort`, `han`, `kastet`, `rett`, `stille`, `hus`, `ta på`.

#### IF1 — Provider set: ordbank, kaikki. dict.cc dropped
dict.cc gives at most one table per PoS. It has no homographs (only "book" for
`bok`, never "beech"), no participles, no phrases and no adverbs. It reports the
*query* as `lemma`, and its forms carry annotations (`liten [m] / lita [f]`,
`lille [best. sg.] / små [pl.]`). It is also a live, sequential call per
pair × variant. Every table we pulled matched ordbank's forms, with fewer variants.
The operator dropped it from `/inflections`. Its `/translations` and `/tts`
adapters are unaffected.

#### IF2 — Request: the note text as written, and smia reads it
Request: `{text, lang, provider, pos?}`. `word` is renamed `text`, like every
other kind. stabbur sends the note's text unmodified. smia derives from it:

| text | detected pos | gender | looked up as | rule |
|---|---|---|---|---|
| `ta (på)` | — | — | `ta` | anything in parentheses is extra info and is ignored |
| `å stille` | verb | — | `stille` | infinitive marker |
| `et ting` / `ei jente` | substantiv | et / en-ei | `ting` / `jente` | article |
| `stille om`, `glede seg` | verb | — | `stille` + particle `om` | a trailing particle or `seg` marks a verb |
| `ta opp` | verb | — | the provider's `ta opp` headword if it has one, else `ta` + `opp` | multi-word headword first |
| `kastet` | — (taken from the first candidate) | — | `kastet` | no text signal |

- **Particle carry.** A particle verb's paradigm carries the particle through
  every form: `ta på` → `tar på`, `tok på`, `har tatt på`, participles likewise.
  Its `lemma` is `ta på`.
- **Precedence.** An explicit `pos` hint beats the PoS read from the text.
- **Particle list.** The set of recognised particles/adverbs (`om`, `opp`, `ut`,
  `på`, `inn`, `av`, `ned`, `fram/frem`, `til`, `over`, `bort`, `igjen`, `seg`, …)
  is the builder's (tier 2). It must cover at least the words in acceptance.

#### IF3 — Ranking ladder, and the response
Response: `{provider, detected:{pos, lemma}, candidates:[{lemma, pos, paradigm}]}`.
- `detected.pos` is the hint if given, else what the text says, else the first
  candidate's `pos`.
- *(`detected.gender` was removed 2026-12-06: a noun's `detected.lemma` carries
  its article, so the gender is readable from it and from the paradigm's
  `article` slot. The gender class still drives the IF3 ranking internally.)*
- `detected.lemma` is the text as looked up: parentheses, `å` and the article removed.

Candidates are ordered by the ladder below. The first candidate is the one to
take (X1, order-only):

1. PoS matches, gender matches, the looked-up word **is** the lemma
2. PoS matches, gender matches, the word is only a form of the lemma
3. PoS matches, gender differs, lemma
4. PoS matches, gender differs, form
5. … the same four steps with PoS not matching

- A dimension the request gives no signal for (no hint and no text PoS, or no
  article) is neutral. It neither promotes nor demotes.
- Within one rung, order is stable and the builder's choice (tier 2).
- The ladder only orders; it never removes a candidate (X3).

#### IF4 — Candidate identity and variants
- One candidate per **lemma × PoS × gender class**. `en` and `ei` are one class
  (a masculine and a feminine paradigm of one lemma merge); `et` is its own class.
- Two different lemmas spelled the same (ordbank's `bok` "book" and `bok` "beech")
  stay separate candidates. The operator judged that sufficient: no gloss, no
  `lemma_id` exposed.
- Spelling variants inside one class are merged into the slot, joined with `/`
  with no spaces. The et/en-form comes first (`kastet/kasta`, `boken/boka`), and
  the merged article is `en/ei`.
- This replaces the current spec's "a table SHALL NOT be split into one candidate
  per gender": `en`+`et` nouns (`do`) now give two candidates.

#### IF5 — `lemma` is the base form
- verb: the infinitive without `å`, particle included (`ta på`)
- adjektiv: positiv (`liten`)
- substantiv: article + indefinite singular (`en/ei bok`, `et ting`)
- every other PoS: the headword

Never the query (dict.cc's bug).

#### IF6 — Shapes
- **substantiv:** `article`, `sg_indef`, `sg_def`, `pl_indef`, `pl_def`
- **verb:** `infinitiv`, `presens`, `preteritum`, `perfektum`, plus
  `perfektum_partisipp` (m/f), `perfektum_partisipp_nøytrum`,
  `perfektum_partisipp_flertall` (plural = definite), `presens_partisipp`
- **adjektiv:** `positiv`, `nøytrum`, `flertall`, `komparativ`, `superlativ`.
  Indefinite forms only:
  - `flertall` holds the plural, which also serves as the definite for regular
    adjectives;
  - the definite singular (`lille`, `vesle`), the feminine (`lita`) and the
    definite superlative (`minste`) are not in the shape;
  - `liten`'s `lille` is the accepted loss.
- **adverb:** `form`, `komparativ`, `superlativ`
- **every other PoS** (pronomen, determinativ, preposisjon, …): `paradigm: {}`.
  `han`/`ham` is deliberately not kept.

A slot the source has no form for is absent. In particular, kaikki has a single
past participle, so it fills `perfektum_partisipp` only and leaves
`_nøytrum`/`_flertall` absent (no copying).

The key names above are fixed here, because stabbur stores exactly these keys.

#### IF7 — Provider repairs
- **ordbank:**
  - variants and m/f paradigms merged per IF4;
  - participle slots filled from `partisipp_hanhun`/`_intet`/`_flertall`
    (`_bestemt` equals `_flertall`) and `partisipp_presens`;
  - imperative, passive and the pronoun case forms stay dropped;
  - non-core groups get the IF8 name instead of the raw first ORDKLASSE token.
- **kaikki:**
  - Tag mapping fixed:
    - `presens` = `present` minus `participle` (today `kaster / kastende`);
    - `flertall` = plural only (today every `definite` form, `lille / vesle / små / minste`);
    - `superlativ` = the indefinite superlative (today `minst / minste`);
    - `presens_partisipp` = `participle,present`.
  - `f or m` nouns (empty gender column) → `en/ei`, not the `en` fallback.
  - **Form-of entries are redirected** to their lemma:
    - `hus` verb ("imperative of huse") → the `huse` verb;
    - `lita` → `liten`;
    - `bok` "alternative form of bøk" → `bøk`.
    The redirected candidate then merges with the real lemma's candidate per IF4.

#### IF8 — One PoS vocabulary, identical in smia and stabbur
`substantiv`, `verb`, `adjektiv`, `adverb`, `preposisjon`, `konjunksjon`,
`subjunksjon`, `pronomen`, `determinativ`, `interjeksjon`, `egennavn` (kaikki
`name`), `tallord` (`num`), `uttrykk` (`phrase`, `proverb`, `prep_phrase`).

- kaikki's `prefix`, `suffix`, `symbol` and `character` entries are dropped from
  `/inflections`.
- kaikki's tiny leftover classes (`article` 8, `contraction` 4, `interfix` 3,
  `particle` 3) are mapped onto one of the thirteen values or dropped. The
  builder chooses per class (tier 2).
- The `pos` hint accepts exactly these thirteen values. This amends X2 and the
  candidate-contract spec for every kind.

#### IF9 — Cache
`/inflections` cache rows from before this change are not served: they have a
different request field, shape and ranking. The builder invalidates them the same
way as `/examples` (tier 2).

### /inflections risks
- **Particle detection false positives.** A noun phrase ending in a particle-like
  word could be read as a verb. → The PoS hint wins, and detection only orders,
  never filters.
- **Merging m/f paradigms hides a real gender restriction.** → Only `en`+`ei`
  merge, as the operator specified. Bokmål treats them as interchangeable for
  almost all nouns.

