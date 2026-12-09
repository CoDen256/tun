# Design — senses-and-expressions

## Context

When this design session started (2026-12-09), `/examples` returned four
types in one list (`expression`, `example`, `quotation`, `sentence`) from six
providers. `/definitions` had just been split off `/translations` by
`definitions-split` (built, not archived). ordbokene has served
`/definitions` since `ordbokene-definitions`. All the samples below are live
ord.uib.no responses, taken on 2026-12-09.

Two defects in the current ordbokene `/examples` adapter shaped the
decisions:

- **An expression's sense is built only from definitions that have
  examples.** `den stille uke` and `stille vann har dypest grunn` have a
  definition on ordbokene.no, but come back with no `sense`.
- **Expressions are capped at 10**, so most of `ta`'s sub-articles,
  `ta seg inn` among them, are never seen. `ta av`'s eight definitions are
  merged into one `;`-joined `sense` over twelve examples, so no example can
  be told apart by meaning.

## Goals / Non-Goals

**Goals:**
- One sense = one `/definitions` candidate, carrying its examples.
- Fixed expressions on their own kind, nested by meaning.
- No candidate ever shows a sense that belongs to another headword.

**Non-Goals:**
- **Merging senses across providers.** There are no shared sense ids
  between dictionaries. ordbokene splits verb `stille` into 12 senses and
  lexin into 3, and dict.cc has no Norwegian definition at all. Matching
  them is guessing, which breaks the rule that providers look up and never
  synthesize, and D-S1's one provider per call. Merging is the operator's act
  in stabbur: pick a base sense, then attach `en`/`de` equivalents from
  another provider.
- **stabbur's note model.** Owed; see the proposal.
- **Free-text occurrences.** Dropped by decision SE1, not deferred.

## Decisions

### SE1 — `/examples` is removed
The kind, its routes (`POST /examples`, `GET /examples/{id}`), its registry
entry and every adapter registered under it are removed. `example_text.py`
(the sentence normaliser, only `/examples` uses it) goes too.

Where its content goes:
- **Usage examples** → the sense they illustrate, on `/definitions` (SE2).
- **Fixed expressions** → `/expressions` (SE4).
- **`quotation`** → dropped, from every provider.
- **Free-text and corpus `sentence`s** → dropped. kaikki's full-text search
  goes, and with it the wrong-sense bug.

The operator considered and rejected a corpus fallback. The use cases were
notes with no dictionary coverage (captured phrases, slang) and full natural
sentences for cards. Neither is a need that has actually come up, and a
sentence with no sense attached recreates the original problem. If one comes
up, it returns as a small `/sentences` kind with no sense field.

The `tatoeba` and `leipzig` data stays in the database until the provider
walk decides whether they feed `/expressions` (pending).

*Alternative rejected:* keeping `/examples` with `type: usage` groups
(`{type, pos, gender, definitions, examples}`). That was the operator's first
proposal in this session, superseded once it was clear a usage group *is* a
sense.

### SE2 — a `/definitions` candidate is one sense
```
{entry, pos?, gender?, labels?, definitions: {nb?, en?, de?}, examples?: [{nb, en?, de?}]}
```

**Fields:**
- **`definitions`** replaces DF3's scalar `definition`. It is keyed by
  language, because one meaning can be explained in several languages: lexin
  aligns its bokmål and English dictionaries by entry id, and dict.cc gives
  `en`/`de` equivalents.
  - A provider fills only the languages it actually holds for that sense.
  - Each value is one string, with the same `;`/`/` conventions as
    `candidate-contract`.
- **`examples`** are the sense's own examples, in source order.
  - Each is an object keyed by language: `nb` always, `en`/`de` only where
    the source aligns a translation of that example.
  - Omitted when the sense has none, never `[]`.
- **`gender`** is a scalar article: `en`, `ei`, `et` or `en/ei`. It is
  present only on nouns.
- **`labels`** is a list of plain strings with no brackets: register, domain
  and grammar labels in the source's wording, source-side first.
  - Omitted when empty.

`gender` and `labels` replace DF3's `senses` (`[labels] {article}`). The
operator asked for separate fields once a candidate *is* a sense, because a
field named `senses` on a sense reads wrong.

**A sense is one `(pos, gender, definition)` group.** A source that files
examples of one definition under a "used as another part of speech" note
gives two senses: the same `definitions`, a different `pos`, and each with
its own examples.

**A sense with a definition and no examples is a candidate.** So is a sense
with examples and no definition text: `definitions` is then omitted. A node
with neither yields nothing.

**Key order:** `entry`, `pos`, `gender`, `labels`, `definitions`,
`examples`. It is re-imposed on every way out, as in DF3.

The scalar `pos`, the top-level `headword`, the `pos`-hint ordering (DF9) and
the exact-headword rule (DF6) are unchanged. What a sense contains per
provider is settled one provider at a time, in the SE6+ decisions below.

### SE3 — text as the source writes it
Definitions, examples and expressions are returned as the source writes
them: no capitalisation and no added final punctuation. `ta tauet` stays
`ta tauet`; capitalised and dotted, as `Ta tauet.`, it reads as an
imperative the source never meant. Whitespace is still collapsed.

### SE4 — `/expressions` is its own kind
**Request:** `POST /expressions {query, lang?, provider, pos?}` and
`GET /expressions/{id}`, on the shared lookup cache. `lang` defaults to `nb`
and is the only value supported. The usual `candidate-contract` rules apply:
- `pos` is a hint that orders and never filters.
- An article in `query` is a gender hint.
- The caller names one provider per call.

**Response:**
```
{provider, headword, candidates: [{expression, pos?, meanings: [{definitions?, examples?}]}]}
```
- **`headword`** is computed the same way as on `/definitions`.
- **`expression`** is the expression as the source prints it (SE3).
- **`pos`** is the scalar PoS of the queried word *inside* the expression.
  That is the PoS of the source entry the expression is printed under, not
  the PoS of the phrase as a whole.
- **`meanings`** has one member per definition of the expression, in source
  order. `definitions` and `examples` follow SE2's shapes and omission rules.
  A meaning with neither field is not emitted.

**No `limit`.** A provider returns every expression it prints for the word.

**Order:**
1. Candidates whose `pos` matches the hint.
2. Candidates whose gender matches the article in `query`.
3. Fewer words beyond the headword first.
4. Source order.

Expressions are not attached to the note's senses. They are suggestions for
*other* notes (operator), which is why they are their own kind and not a
field on a sense.

### SE5 — nested, not flat
Each expression is one `/expressions` candidate with its meanings inside it,
not one candidate per meaning. The operator: "from `ta av` there is only one
note, which has multiple definitions and for each definition multiple
examples."

### SE6 — ordbokene on `/definitions`
This is `ordbokene-definitions`' candidate rule (one candidate per definition
node with its own explanation; wrapper nodes recursed into), with these
changes:

- **`definitions.nb`** is the node's resolved explanations. This is
  unchanged text, moved into the language-keyed object. ordbokene fills
  `nb` only.
- **`examples`** are the `example` nodes directly under that definition
  node, `$`-resolved as the old `/examples` adapter did (`[{nb}]`).
- **"Used as another PoS"** (`brukt som adverb:`): the sub-node's examples
  form a second sense with that `pos` and the enclosing node's
  `definitions`. Before, they yielded nothing on `/definitions`. Sample:
  `stille`, `uten bråk og uro; lydløs` gives an `adjektiv` sense (`det er et
  stille og fredelig sted`, …) and an `adverb` sense (`snøen falt tett og
  stille`, …).
- **`gender`** comes from the paradigm tags, as the article rule in
  `ordbokene-definitions` already derives it, now emitted as a field.
- **`labels`** comes from the colon-prefix label rule of
  `ordbokene-definitions`, now plain strings (`i norsk folkemusikk`).
- **Sub-articles** still contribute nothing to `/definitions` (DF6). They
  are served on `/expressions` now, no longer on `/examples`.

### SE7 — ordbokene on `/expressions`
**Source:** the `sub_article` nodes, at any depth, of the queried word's
**own** articles. These are the articles `/definitions` accepts by the
exact-lemma rule, so the result is exactly what ordbokene.no prints on that
word's page. No extra requests are made beyond the article fetches the
lookup already does.

Expressions filed under another headword are not looked for. For example,
`stille sitt lys under en skjeppe` is filed under *lys*; ordbokene's suggest
index could find it, but at one fetch per expression. Operator: "do only what
I see in the UI."

**Fields:**
- **`expression`**: the sub-article's lemma. A `[a|b]` slot is written
  `a/b`: `stille klokka etter [noe|noen]` → `stille klokka etter noe/noen`,
  one candidate.
- **`pos`**: the PoS of the article the sub-article sits in.
- **`meanings`**: one per definition node of the sub-article with its own
  explanation, by SE6's node rule. `definitions.nb` is that node's
  explanations, and `examples` are its examples.

**What is dropped:**
- Explanations that are only a "Se: …" cross-reference are navigation, not
  meaning, and are dropped.
- A meaning left with neither definition nor examples is dropped.

**Samples:**
- `ta seg inn` → two meanings: `komme seg inn` with `de tok seg inn gjennom
  vinduet`, and `få igjen krefter; samle seg` with `ta seg inn etter VM`.
- `den stille uke` → one meaning with a definition and no examples.

## Risks / Trade-offs

- **Breaking for every `/definitions` and `/examples` caller.**
  - stabbur's Examples field errors and its translations parsing breaks
    until the owed amendment lands.
  - Deploy order: smia and stabbur together, or stabbur first behind a shape
    check.
  - This is recorded in OPERATOR-CHECKLIST.md.
- **Spec sync.** This change MODIFIES or REMOVES requirements that are ADDED
  by unarchived changes (`definitions-split`, `ordbokene-definitions`,
  `smia-provider-unification`'s examples-api). Archive only after those are
  archived. The same hazard applies to `/ipa`, `/tts` and `/translations`.
- **Cache.** Pre-change `/definitions` rows hold the old candidate shape, and
  `/examples` rows become unreachable. Whether they are purged or the cache
  is versioned by key is the builder's call (tier 2, as IF9/AF9/PA11).
- **`/expressions` for very common verbs** (`ta`, `gå`) returns dozens of
  candidates with no `limit`. That was accepted: it mirrors the page.
