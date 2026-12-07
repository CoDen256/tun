## Context

Operator design session, 2026-12-07 (batch `shadow-smia-pronunciation`, package
*smia afterfixes /inflections*). It amends `smia-provider-unification` IF2, IF3, IF5,
IF6 and `candidate-contract`'s list rules, all for `/inflections`. Those decisions stay
in that change's design.md. Where this design differs, this one wins.

## Decisions

### AF1 — perfektum carries `har`, infinitiv carries `å`
Always, for every provider: `infinitiv: "å kaste"`, `perfektum: "har kastet"`.
Bokmål's `er`-perfect (`er kommet`) isn't produced, because `har` is always grammatical.
The participle slots carry no auxiliary.

### AF2 — `pos` is a scalar on `/inflections`
`pos: "verb"`. A candidate is one lemma × PoS × gender class, so it can't hold two.
Every other kind keeps the list, because one merged answer there really serves several
PoS (`/ipa`, dict.cc `/tts` `rett`). Request `pos` stays a scalar hint, as before.

### AF3 — no `gender` on `/inflections` candidates
A noun's gender lives only in `paradigm.article` (and so in the headword). The
ranking still uses the gender class internally (IF3). Other kinds keep their
`gender` list.

### AF4 — `lemma` → `headword`
The citation form: verb `å kaste` / `å ta opp` (particle included), noun
`en/ei bok` / `et ting`, adjective `liten`, otherwise the provider's headword as is
(`han`, `Oslo`). Never the query when the query is an inflected form (IF5 unchanged).

### AF5 — `detected` is what the text says, nothing else
`detected: {pos?, lemma, article?, particle?, complement?}`. Absent keys are omitted,
never `null`.

| query | detected |
|---|---|
| `å stille opp (med)` | `{pos: verb, lemma: stille, particle: "opp", complement: "med"}` |
| `å legge seg ned` | `{pos: verb, lemma: legge, particle: "seg ned"}` |
| `glede seg (over)` | `{pos: verb, lemma: glede, particle: "seg", complement: "over"}` |
| `ta opp` | `{pos: verb, lemma: ta, particle: "opp"}` |
| `en bil` / `ei bok` / `en/ei bok` / `et lys` | `{pos: substantiv, lemma: …, article: <as typed>}` |
| `glad (i)` | `{lemma: glad, complement: "i"}` |
| `bil`, `kastet` | `{lemma: …}` only |

Rules (operator, the stabbur note-text convention):
- `å` → verb; a leading `en`, `ei`, `et` or `en/ei` → substantiv, and that article
  is echoed **as typed**.
- A parenthesised part is the **complement**: a preposition or any optional extra.
  It is not named "preposition", and it isn't used for lookup.
- Everything after the first word, outside parentheses, is the **particle**, which can
  be several words (`seg ned`). Only verbs take an unparenthesised tail (nouns and
  adjectives put theirs in parentheses), so a multi-word query is a verb + particle
  with or without `å`. Multi-word non-verbs (`i dag`) don't inflect, and stabbur
  never asks `/inflections` for expressions. The accepted cost is that such a
  query reads as a verb.
- **No fallback.** `detected.pos` is the PoS the text asserts, or absent. It is no
  longer the hint and no longer the first candidate's (this reverses IF3's
  `detected.pos` rule). The request's `pos` hint still orders candidates (X3).
- `TRAILING_PARTICLES` is no longer used by `parse_query`. The match-key helpers
  (`strip_trailing_particles`) are out of scope.
- `parse_query` is shared, so every kind reads a query this way. On the other kinds
  only the ranking signals (PoS, article) and the lookup string are used; `detected`
  exists only on `/inflections`.

Lookup is unchanged in spirit (IF2): the provider's multi-word headword first
(`ta opp` in kaikki), otherwise the head verb with the particle carried.

### AF6 — particle carry stops at the finite forms
When smia carries the particle itself, it appears in `infinitiv`, `presens`,
`preteritum` and `perfektum` (`å ta opp`, `tar opp`, `tok opp`, `har tatt opp`). It does
not appear in `presens_partisipp`, `perfektum_partisipp`, `_nøytrum` or
`_flertall`: those slots are **absent**. The real forms are compounds (`opptatt`,
`oppseende`), often separate lemmas with their own meaning, and suffixing the particle
yields non-words (`seende opp`, `gledende seg`). When the provider holds the multi-word
headword (kaikki `ta opp`), its own forms are used as they are.

### AF7 — slot order is a guarantee
Canonical order per PoS:
- substantiv: `article, sg_indef, sg_def, pl_indef, pl_def`
- adjektiv: `positiv, nøytrum, flertall, komparativ, superlativ`
- verb: `infinitiv, presens, preteritum, perfektum, presens_partisipp,
  perfektum_partisipp, perfektum_partisipp_nøytrum, perfektum_partisipp_flertall`
  (`presens_partisipp` moved up)
- adverb: `form, komparativ, superlativ`

Root cause found in design: Flask's `jsonify` sorts keys alphabetically, and the
lookup cache is a JSONB column, which doesn't keep key order either. So the paradigm
is rebuilt in canonical order **after the cache read**, and responses aren't
key-sorted. The paradigm stays an object (the operator rejected an ordered list).

### AF8 — identical candidates collapse
Two candidates with the same `headword`, `pos` and `paradigm` become one, keeping the
first one's position. Homographs whose forms differ stay apart (IF4): `stille` gives
one adjective and two verbs (*place* `stilte`, *calm* `stilla/stillet`), and `bok`
keeps both nouns. This applies to both providers.

### AF9 — cache
Pre-change `/inflections` rows are not served, the same way IF9 did it (builder's
choice, tier 2).

## Risks / Trade-offs
- [A multi-word non-verb reads as a verb] → stabbur sends only words, and the
  candidates are still the provider's own (an `i dag` headword keeps its PoS).
- [Dropping participles loses `opptatt` for `ta opp`] → it was wrong before. A
  compound participle belongs to its own lemma, which the operator can look up
  directly.
- [Breaking the shape again] → stabbur's consumer hasn't been built, and
  hover-translate doesn't call `/inflections`.
- [Per-kind exceptions to the list contract] → named in `candidate-contract`, so a
  reader of that spec sees them.
