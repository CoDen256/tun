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

- **X1 — Unified shape + best pick.** Chosen over "shape only" (stabbur keeps
  guessing) and "smia runs all of Prefill" (reverses D70, smia would need the
  operator's provider order). `best: true` on at most one candidate; stabbur's
  Prefill takes the best candidate of each provider it walks. **Exception:
  `/examples` carries no `best`** (E4) — stabbur picks per type there.
- **X2 — Structured `pos`, Norwegian canonical vocabulary.** Replaces the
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
- **E2 — Display-only metadata.** `translation?`, `pos?`, `sense?`, `type`,
  `expression_examples?`. stabbur stores only `example`. Fields a provider
  cannot fill are omitted, never placeholders.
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
- **K5 — Output.** `{example, translation?, pos?, sense?, type: example |
  quotation}`; `sense` = the sense's English gloss(es) joined `; ` (display
  only, operator chose to show it); `translation` = kaikki's English.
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
  sentences; `translation` = every linked English version joined ` / ` in
  link order (`You're right. / You are right.`).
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

### Inflected queries across all five providers (operator question, 2026-12-02)

After this change every examples provider answers an inflected query:
kaikki via lemma resolution + full-text (K1, new); ordbokene's API resolves
inflection itself (verified `stilte`, `mannen`, `menn`); lexin's search
resolves it too (verified `stilte`→`stille`, `mannen`/`menn`→`mann`,
`huset`→`hus`/`huse`, `bøker`→`bok`) and L1 filters its noise (compounds,
entries only mentioning the form); tatoeba and leipzig via Ordbank
expansion, exact form ranked first (T5, Z1).

## Risks / Trade-offs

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
