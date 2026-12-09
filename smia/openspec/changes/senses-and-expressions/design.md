# Design — senses-and-expressions

## Context

When this design session started (2026-12-09), `/examples` returned four
types in one list (`expression`, `example`, `quotation`, `sentence`) from six
providers. `/definitions` had just been split off `/translations` by
`definitions-split` (built, not archived). ordbokene has served
`/definitions` since `ordbokene-definitions`. All the samples below are live
ord.uib.no and LEXIN responses, taken on 2026-12-09.

Defects in the current adapters that shaped the decisions:

- **ordbokene `/examples` builds an expression's sense only from
  definitions that have examples.** `den stille uke` and `stille vann har
  dypest grunn` come back with no sense at all.
- **ordbokene `/examples` caps expressions at 10.** Most of `ta`'s
  sub-articles (`ta seg inn` among them) are never seen. `ta av`'s eight
  definitions are merged into one `;`-joined sense over twelve examples, so
  no example can be told apart by meaning.
- **kaikki's full-text search attaches the sense of whatever entry a hit is
  filed under.** `Kunden har alltid rett` comes back for `rett` with the
  sense "a customer".

## Goals / Non-Goals

**Goals:**
- A `/definitions` candidate has the shape of a stabbur note: one word, one
  PoS, one gender, with its definitions inside, each carrying its examples.
- Fixed expressions on their own kind, in the same shape, as suggestions for
  new notes.
- No candidate ever shows a sense that belongs to another headword.

**Non-Goals:**
- **Merging senses across providers.** There are no shared sense ids
  between dictionaries. ordbokene splits verb `stille` into 12 senses and
  lexin into 3, and dict.cc has no Norwegian definition. Matching them is
  guessing, which breaks the rule that providers look up and never
  synthesize, and D-S1's one provider per call. Merging is the operator's
  act in stabbur.
- **stabbur's note model.** Owed; see the proposal.
- **Free-text occurrences.** Dropped by decision SE1, not deferred.

## Decisions

### SE1 — `/examples` is removed
The kind, its routes (`POST /examples`, `GET /examples/{id}`), its registry
entry and every adapter registered under it are removed. `example_text.py`
(the sentence normaliser, only `/examples` uses it) goes too.

Where its content goes:
- **Usage examples** → the definition they illustrate, on `/definitions`
  (SE2).
- **Fixed expressions** → `/expressions` (SE4).
- **`quotation`** → dropped, from every provider.
- **Free-text and corpus `sentence`s** → dropped.

The operator considered and rejected a corpus fallback. The use cases were
notes with no dictionary coverage and full natural sentences for cards.
Neither is a need that has actually come up, and a sentence with no sense
attached recreates the original problem. If one comes up, it returns as a
small `/sentences` kind with no sense field.

The `tatoeba` and `leipzig` providers are removed with their data (SE13).

### SE2 — one shape for both kinds: an entry with its definitions
```
/definitions candidate:  {entry, pos?, gender?, definitions: [item]}
/expressions candidate:  {expression, pos?, definitions?: [item]}
item:                    {definition?: {nb?, en?, de?}, complement?, labels?, examples?: [{nb, en?, de?}]}
```

**A `/definitions` candidate is one `(entry, pos, gender)` group** (operator:
group it "as we do in the expressions"). Every source entry, article or
homograph with the same entry, PoS and gender feeds the same candidate.
ordbokene's two `stille` verb articles therefore become one verb candidate,
and a candidate has the shape of a stabbur note.

**Candidate fields:**
- **`entry`**: the source's term with annotation groups removed, and with
  a parenthesised complement moved to the item (SE3).
- **`pos`**: scalar.
- **`gender`**: a scalar article (`en`, `ei`, `et`, `en/ei`), on nouns
  only.

**An item is one definition (one sense).** Its fields:
- **`definition`** is keyed by language. Each value is one string, the same
  sense in that language; a provider fills only the languages it holds. The
  operator: "it's the same definition, just different langs."
- **`labels`** are per item, because they belong to a sense. They are plain
  strings with no brackets: register, domain and grammar labels in the
  source's wording, source-side first.
- **`examples`** are the sense's own examples, in source order. Each is
  keyed by language: `nb` always, `en`/`de` only where the source aligns a
  translation of that example.
- An item has `definition`, `examples` or both, and an item with neither is
  not emitted. Absent fields are omitted, never `[]`, `{}` or `null`.

**Key order:** candidate `entry`/`expression`, `pos`, `gender`,
`definitions`; item `definition`, `complement`, `labels`, `examples`. It is
re-imposed on every way out.

**History.** Earlier in this session the shape was one candidate per sense
with `definitions:{…}` at the top, and before that `meanings`/`definitions`.
The operator renamed `meanings` → `definitions` and `definitions` →
`definition`, then grouped `/definitions` the same way as `/expressions`.
`gender` and `labels` replaced DF3's `senses` (`[labels] {article}`) as
separate fields.

### SE3 — `complement` marks a sense that comes with a preposition
An item MAY carry `complement`, the preposition or particle a sense requires.
It is filled **only where the source marks it structurally**. Today that is
LEXIN's parenthesised oppslagsord: `stille opp (for)` gives the item a
`complement: "for"` under entry `stille opp`.

It is never inferred from examples. Operator's case: `glad i` / `glad for`.
- LEXIN shows the preposition only inside the examples of two `glad`
  entries (`glad i mat`, `være glad for noe`).
- ordbokene files `være glad i` and `være glad til` as sub-articles, which
  are on `/expressions`.

So `glad` gets no complement; guessing one would be synthesis. The name
matches `/inflections`' `detected.complement` (`inflections-afterfixes`).

### SE4 — `/expressions` is its own kind
**Request:** `POST /expressions {query, lang?, provider, pos?, limit?}`
(`lang` as SE14) and
`GET /expressions/{id}`, on the shared lookup cache. `lang` defaults to `nb`
and is the only value supported. The usual `candidate-contract` rules apply:
- `pos` is a hint that orders and never filters.
- An article in `query` is a gender hint.
- The caller names one provider per call.

**Response:** `{provider, headword, candidates}`. `headword` is computed the
same way as on `/definitions`.
- **`expression`** is the expression as the source prints it.
- **`pos`** is present only when the expression is a source entry of its
  own with its own word class (a LEXIN entry such as `ta av`).
- **Idioms and sub-articles carry no `pos`.** The PoS of the article they
  are printed under often does not match the expression: `gå stille i
  dørene` is filed under the adjective `stille` (operator).
- **`audio`** (SE15) is `true` when the provider holds a human recording.
- **`definitions`** follows SE2. A candidate with no items at all (a bare
  compound, an idiom printed with no meaning) is still returned, without
  `definitions`. It is still a note worth suggesting (operator).

Expressions are not attached to the note's senses. They are suggestions for
*other* notes (operator).

### SE5 — order and `limit`
**`/definitions` order** is unchanged from DF9:
1. The `pos` hint, or else the text's own PoS signal.
2. The article in `query`.
3. Provider order.

**`/expressions` order** (operator, 2026-12-09):
1. **PoS tier.** With a hint, candidates whose `pos` matches come first, then
   those with **no** `pos`, then those with another `pos`. Without a hint,
   this tier does nothing.
2. **Gender.** Candidates matching the article in `query` come first.
3. **Richness.** Candidates with at least one item carrying examples come
   first, then candidates with definitions only, then candidates with no
   `definitions` at all.
4. **Fewer words beyond the headword.**
5. **Source order.**

So a bare compound never leads. With a hint it sits between the matching
and the non-matching PoS; without a hint it comes last.

**`limit`** is an optional request field on both kinds, counting
candidates; absent means all. It is applied after ordering and after the
cache read, so it is not part of the cache identity, the same as the `pos`
hint. LEXIN's own upstream cap of 10 entries per search still bounds what
lexin can return.

### SE6 — text as the source writes it
Definitions, examples and expressions are returned as the source writes
them: no capitalisation and no added final punctuation. `ta tauet` stays
`ta tauet`; capitalised and dotted, as `Ta tauet.`, it reads as an
imperative the source never meant. Whitespace is collapsed.

### SE7 — ordbokene on `/definitions`
This is `ordbokene-definitions`' node rule (one item per definition node
with its own explanation; wrapper nodes recursed into), regrouped by SE2.

- **`definition.nb`** is the node's resolved explanations (unchanged text).
  ordbokene fills `nb` only.
- **`examples`** are the `example` nodes directly under that node,
  `$`-resolved (`[{nb}]`).
- **"Used as another PoS"** (`brukt som adverb:`): the sub-node's examples
  form an item with the enclosing node's `definition`. That item goes into
  the candidate of the named PoS: for `stille`, `uten bråk og uro; lydløs`
  appears in the `adjektiv` candidate and, with the adverb examples, in an
  `adverb` candidate.
- **Homograph articles** with the same lemma, PoS and gender merge into one
  candidate, keeping article order.
- **`gender`** comes from the paradigm tags. **`labels`** come from the
  colon prefix (plain strings, per item).
- **Sub-articles** contribute nothing here (DF6); they are on
  `/expressions`.

### SE8 — ordbokene on `/expressions`
**Source:** the `sub_article` nodes, at any depth, of the queried word's
**own** articles. These are the articles `/definitions` accepts, so the
result is exactly what ordbokene.no prints on that word's page. No extra
requests are made: an expression filed under another headword (`stille sitt
lys under en skjeppe`, under *lys*) is not looked for. Operator: "do only
what I see in the UI."

**Fields:**
- **`expression`**: the sub-article's lemma. A `[a|b]` slot is written
  `a/b`, as one candidate (`stille klokka etter noe/noen`).
- **No `pos`** (SE4).
- **One item** per definition node of the sub-article with its own
  explanation.

**What is dropped:**
- "Se: …" cross-reference explanations are navigation and are dropped.
- An item left with neither definition nor examples is dropped.

### SE9 — lexin on `/definitions`
- **`lang: nb` only, filling `nb`.** LEXIN's English dictionary is not aligned to the
  Norwegian one: an id coincides only when the English search happens to
  hit the same entry. That was verified live; `provider-contract-unify` LX1
  stands. lexin fills `nb` only.
- **Entries contribute** when their oppslagsord equals `headword` with
  parenthesised groups removed (DF7, unchanged). Each LEXIN entry is one
  item: `definition.nb` from `def`, and `examples` from `eks`.
- **Grouped by `(entry, pos, gender)`** (SE2). `stille opp` and `stille opp
  (for)` are one `stille opp` candidate with two items, the second carrying
  `complement: "for"` (SE3).
- **`labels`** for an item:
  - the entry's register note (`kom`, minus the `pol-N`/`hom-N`
    bookkeeping)
  - a leading parenthesised usage note of the definition: `(om tid:) vare,
    pågå` → label `om tid`, definition `vare, pågå`
  - the entry's grammar note (`grm`): `brukes også som adverb`
- **A `grm` "brukes også som adverb" is NOT split into an adverb
  candidate.** LEXIN does not say which examples are adverbial (unlike
  ordbokene), and guessing at the adjective/adverb boundary is exactly where
  it would fail. The note is kept as a label, and `pos` stays as LEXIN
  gives it.

### SE10 — lexin on `/expressions`
Three sources, all from the one search the lookup already makes:

1. **Related articles.** These are entries whose oppslagsord (with `~`
   removed and a parenthesised complement moved to the item) is not
   `headword` but contains it as whole words (`ta av`, `stille opp`,
   `stille inn`), or whose `~`-separated part equals it (`fram~stille` →
   `framstille`).
   - They are grouped by `(expression, pos)`, one item per entry with its
     definition and examples.
   - They carry their **own** `pos`.
2. **Idioms (`idi`)** of the exact-headword entries.
   - The text before the final balanced parenthesised group is the
     `expression`, and that group is the item's `definition.nb` (the L4
     split).
   - An idiom with no such group is a candidate with no `definitions`.
   - Idioms carry no `pos`.
3. **Compounds (`sms`)** of the exact-headword entries.
   - Each is one candidate: `~` and a trailing inflection tail (` -en/-a`)
     are removed, and duplicates collapse.
   - No `pos`: under adjective `stille` the list holds `still~bilde`, and
     under `glad` it holds `glad~melding` and `glad~gutt`, all nouns.
   - No `definitions`.

**Limitation:** LEXIN returns only its first 10 entries per search; its
`page` parameter is ignored. For `ta`, `ta på` and `ta igjen` are not
reached. This was accepted (SE5's `limit` only ever narrows).

### SE11 — kaikki on `/definitions` (new provider for this kind)
kaikki joins `/definitions` on **`lang: nb`, filling `en`** (SE14). Any other
`lang` is the unsupported-language error.

- **Entries contribute** when their word equals `headword` (exact, no
  containment). Entries with the same word, PoS and gender merge into one
  candidate, keeping dump order: `stille`'s two verb etymologies become one
  verb candidate.
- **Each sense is one item:**
  - `definition.en` is its gloss(es), joined by `; `.
  - `examples` are its `example`-type examples, as `{nb, en}` with kaikki's
    own aligned translation. Quotations are dropped.
- **`gender`** comes from the sense or head gender tags (`masculine` →
  `en`, …).
- **`labels`** keep the usage, register and topic tags as kaikki writes
  them (`archaic`, `transitive`, `figuratively`, `idiomatic`, `medicine`).
  Gender tags become `gender`. Inflection-only tags (`indeclinable`) are
  dropped, because they describe the word, not the sense.
- **`form-of` and `alt-of` senses are not senses**: `rett` (verb) is the
  imperative of `rette`. They are dropped, and an entry left with no item
  yields no candidate.
- **Full-text search is gone** with `/examples` (SE1). That fixes
  `Kunden har alltid rett` → "a customer".

How the importer stores senses that have no examples, the tags and
`derived` is the builder's call (tier 2): the `kaikki_example` table holds
only senses with examples today.

### SE12 — kaikki on `/expressions`
**Source:** the `derived` list of the exact-headword entries. This is what
the word's own Wiktionary page lists (operator: no containment search across
all headwords, even though it would be a local query). `holde tunga rett i
munnen` and `ta det rolig`, which `rett`'s and `ta`'s pages do not list, are
not returned.

- A `derived` item that is itself a kaikki entry (`rett og slett`, `ta vare
  på`, `ta knekken på`) is filled from that entry by a local exact lookup,
  under SE11's item rules. It takes its own `pos` when that is canonical;
  `phrase`/`proverb` give no `pos`.
- Any other `derived` item (`loddrett`, `godta`) is a bare candidate.
- Duplicates collapse to the richest form.

*Build note 2026-12-09:* `loddrett`, `vannrett` and `godta` turned out to
be kaikki entries of their own, so "a derived item that is itself a kaikki
entry is filled" would have filled them, against the examples above and
SX28/SX29. The builder read the rule as the examples show it: only
**multi-word** derived items (containing the headword as whole words) are
filled from their entries; single-word compounds and derivations are bare,
as LEXIN's compounds are (SE10). The expressions-api spec was amended to
say so.

### SE13 — tatoeba and leipzig are removed from smia, data included
Once `/examples` is gone, neither has a role:
- **tatoeba** has no senses, so it cannot serve `/definitions`. On
  `/expressions` it could only offer the sentences it tags `idiom` or
  `proverb`: **18** in the entire Norwegian set, none for `stille` or
  `rett`, one for `ta`.
- **leipzig**'s collocation "expressions" are adjacent-word frequency
  pairs, with no definitions and with the noisiest text of any source. The
  real ones (`stille opp`) come from ordbokene and lexin with definitions.
  Its tarballs are not even present (bootstrap already skips the import).

The operator chose complete removal (2026-12-09):
- the adapters
- `scripts/import_tatoeba.py`, `fetch_tatoeba_extras.py`,
  `import_leipzig.py`, `import_leipzig_collocations.py`, `_corpus_import.py`
- their `bootstrap.py` steps
- `providers/tatoeba/`
- the `corpus_sentence` and `corpus_collocation` tables, dropped by a new
  alembic migration
- every helper only corpus search used (`_ranking.py`; `_form_expansion.py`
  only if nothing else imports it — `dictcc_api` does today)

The data is reproducible from the upstream downloads.

This is a deliberate, operator-approved data removal, so the builder does
**not** treat the table drop as a tier-3 "destroys data" stop.
`backup/entrypoint.sh`'s comments about the corpus table become stale. That
is owed, not edited, because the package is smia-only.

### SE14 — `lang` replaces `lang_from` / `lang_to`
Both kinds take `lang`, the language of `query`, defaulting to `nb`. There is
no target field: a provider returns **every** target language it holds, as
keys of an item's `definition`. The operator: "just provide for all lang
possible". A request still carrying `lang_from`/`lang_to` gets a 400 naming
the retired field, so stabbur's old calls fail loudly instead of being
half-understood.

Every provider supports **`lang: "nb"` only for now** (operator,
2026-12-09, including `dictcc_static`, whose dump also holds DE-EN):

| provider | `definition` keys on `/definitions` |
|---|---|
| ordbokene, lexin | `nb` |
| kaikki | `en` |
| dictcc_api, dictcc_static | `en`, `de` (both pairs read) |
| google | `nb` (synonyms), `en`, `de` |

This amends the pair rules of `definitions-split` (lexin's `nb→nb`,
dict.cc's pair map) and `ordbokene-definitions`' `nb→nb` requirement.
hover-translate does not call `/definitions` (checked in its source), so
only stabbur owes an update.

### SE15 — dict.cc on `/expressions`, both adapters
`dictcc_api` and `dictcc_static` both serve `/expressions`.

**Correction recorded:** this session first proposed `dictcc_static` only,
claiming the live API caps its results. That was wrong. For `stille` the API
returns 26 NO-DE and 10 NO-EN multi-word entries, including every one the
operator had found missing. They went missing because `/examples` cut
expressions off at 10 (`EXPRESSION_CAP`). The dump is a 2026-11-16 snapshot
of the same database, so small drift from the live API is expected.

**Candidates:** entries whose cleaned Norwegian term (`[…]` and `{…}`
removed) has two or more words and contains `headword` as whole words. A
term equal to the headword (after a leading `å` is removed) belongs to
`/definitions`.

**Fields:**
- **`expression`** is written exactly as dict.cc writes it (casing, `!`,
  `.`, ` / ` kept), with annotation groups removed. Operator: "leave
  expressions as they are".
- **One item per expression:** `en` and `de` merge into one `definition`
  (the operator: the pair "is always the same for the same expression"),
  with several targets in one language joined `/`. Labels from both sides
  are merged and deduplicated.
- **`pos`** is dict.cc's word class; the "others" entries get none.
- **`audio: true`** (`dictcc_api` only) when a contributing entry has a
  human Norwegian recording, from one batched recordings call per pair. That
  call is kept, so `dictcc_api` stays slower than `dictcc_static`, which
  never sets `audio`.

On `/definitions`, a candidate with **exactly one English and exactly one
German** target word gets **one** `{en, de}` item, labels merged and
deduplicated (`å stille` → `to ask` / `fragen`, both `[et spørsmål]`).
Otherwise dict.cc keeps one item per target word **per language**: several
words in a language are not aligned across NO-EN and NO-DE
(`quiet`/`silent`/`still` vs `leise`/`still`), so no pairing is invented.

*Amended 2026-12-09 by the operator, after seeing the built `å stille`
candidate as two one-language items: "it should always merge to a single
two lang definition entry if there is no other entries for each of the
lang, otherwise use separate definitions". The design first said the en+de
merge was safe only for expressions.*

### SE17 — dict.cc glosses are definitions; shared values merge (operator, 2026-12-09)
The operator, after seeing `en fyr` built: "extract [] from dict.cc on the
Norwegian side as nb definition, as well as de/en from [] on the definition
of the target language, but let the context be left in labels, both for
expressions and definitions … merge all the definitions that have the same
nb, or de or en together … if possible fix for others as well".

**Gloss or context.** dict.cc does not mark which bracket is which, so the
split is a heuristic (`_dictcc_terms.is_gloss`), tuned on a survey of every
bracket in both dumps. About 40 % of the bracket rows in each dump read as
glosses (1,652 of 4,476 in no-en, 4,016 of 12,514 in no-de). Context
is:
- objects and complements opened by an article, pronoun or preposition
  (`[et spørsmål]`, `[a question]`, `[for]`, `[jdn.]`)
- names and Latin (`[Canis lupaster]`, `[slekt Fagus]`)
- grammar (`[+Dat.]`, `[-r, -s]`)
- registers
- a curated list of categories (`[stjernebilde]`, `[sjakk]`/`[Schach]`,
  `[food]`)

Categories had to be listed, because as definitions they would read as
translations (`Läufer/Schach`), and no frequency threshold separated them
from real glosses (`mislykkes` ×6 is a gloss, `krystallsystem` ×8 a
category).

**Merge.** `senses.merge_items`, within one candidate: same value in the
same language (casefolded) and same `complement` → one item, transitively.
Values are `/`-joined, as SE15 already joins expression targets, so the
contract keeps a string per language. The earlier 1:1 rule (one English
and one German word → one item) stays, for entries sharing nothing
(`et fyr` lighthouse / Leuchtturm).

**Other providers.** `Groups` applies the same merge, so ordbokene, lexin
and kaikki fold an explanation written twice into one item, with the
examples unioned. Google's items cannot share a value (one language per
item, already deduplicated), and its reverse translations stay the `←`
label: as `nb` values they would chain everything together, because the
headword is in every reverse list.

**Expressions.** SE15's one-item rule stays for unglossed entries
(`umschalten/umstellen`). An entry with a Norwegian gloss
(`å gå bort [dø]`) is its own sense item, merged back if it shares a word.
A sense dict.cc leaves unglossed (`sterben`) stays in the shared item; that
is a gap in the data, not something the code can recover.

### SE16 — google on `/definitions` without a target field
On `lang: "nb"` google makes **two** requests, one for `en` and one for
`de`, each with `dt=bd` and `dt=ss`. The Norwegian `synsets` come back on
both (the recorded `lys` nb→en fixture carries `stearinlys`), so no separate
`nb→nb` call is needed. The operator first chose "en + de + nb synonyms" as
three calls; the third was dropped once the fixtures showed it redundant.

**Items**, grouped into candidates by `(base_form, pos)` per SE2, with
sections ordered `nb`, `en`, `de`:
- `en`/`de` dictionary words: `{definition:{<lang>: word}, labels:["← reverse / translations"]}`,
  by `score` descending.
- `nb` synonym groups (deduplicated, from either response):
  `{definition:{nb: "a / b"}, labels:["synonym"]}`. The label stops a
  synonym from reading like a Norwegian explanation next to ordbokene's.

**Fields google cannot fill:**
- **`pos`** is google's own label (Norwegian, because of `hl=nb`), passed
  through `pos.py`'s canonicaliser. An unrecognised label gives no `pos`
  rather than a non-canonical value.
- **No `gender` and no examples**: google has neither. An article hint
  therefore does not reorder google's candidates.

## Risks / Trade-offs

- **Breaking for every `/definitions` and `/examples` caller.** stabbur's
  Examples field errors and its translations parsing breaks until the owed
  amendment lands. Deploy smia and stabbur together. This is recorded in
  OPERATOR-CHECKLIST.md.
- **Spec sync.** This change MODIFIES or REMOVES requirements ADDED by
  unarchived changes (`definitions-split`, `ordbokene-definitions`,
  `smia-provider-unification`). Archive it only after those.
- **Cache.** Pre-change `/definitions` rows hold the old shape, and
  `/examples` rows become unreachable. Purge or key-version is the builder's
  call (tier 2, as IF9/AF9/PA11).
- **Richness ordering** favours dictionary entries over terse idioms, which
  is intended. A long idiom with examples outranks a two-word one without
  any.
