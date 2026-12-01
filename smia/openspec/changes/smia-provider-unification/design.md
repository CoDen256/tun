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
  Prefill takes the best candidate of each provider it walks.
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
- **E2 — Display-only metadata.** `translation?`, `pos?`, `sense?`, `type?`
  (`example` | `quotation`). stabbur stores only `example`. Fields a provider
  cannot fill are omitted, never placeholders.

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
  source order. Untyped examples (`type` absent) rank as examples.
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
- **K5 — Output.** `{example, translation?, pos?, sense?, type}`; `sense` =
  the sense's English gloss(es) joined `; ` (display only, operator chose to
  show it); `translation` = kaikki's English.
- **K6 — Best pick** = the first candidate after ranking, unless it is a
  tier-7 quotation *and* a non-quotation exists (cannot happen given K2's
  order) — i.e. simply `candidates[0]` when non-empty.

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

No data migration: the lookup cache stores raw provider payloads and every
shaping step runs at the response boundary (as `examples-sentence-normalisation`
D2 established). The kaikki full-text index is derived from the dump by the
existing import path.
