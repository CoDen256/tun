# Tasks

> Extended as each type/provider is locked in during design.

## 1. Cross-type candidate contract

- [ ] 1.1 Canonical PoS mapping helper (source tags → six Norwegian values, else absent) shared by all kinds
- [ ] 1.2 Optional `pos` request field: validated against the six values, part of cache identity, rejected otherwise
- [ ] 1.3 `best: true` marking at the response boundary per kind's rule (not for `/examples`)
- [ ] 1.4 Amend `smia/CLAUDE.md`'s "Part of speech is an ordering signal" section: ordering moves into smia, never-a-filter stays

## 2. /examples shape

- [ ] 2.1 Rename candidate `text` → `example` at the response boundary for all five providers; normaliser + dedup on `example`
- [ ] 2.2 Pass-through of display-only `translation`/`pos`/`sense`/`type`/`expression_examples` where a provider has them
- [ ] 2.3 `type` required on every candidate from the shared vocabulary (expression/example/quotation/sentence); no `best` on `/examples`
- [ ] 2.5 `limit` counts non-expression candidates only; expressions returned in full, capped at 10 (design E5)
- [ ] 2.4 Invalidate pre-change `/examples` lookup-cache rows (purge or key version); note the one-time step for OPERATOR-CHECKLIST

## 3. /examples — kaikki

- [ ] 3.1 Own-list lookup via lemma resolution (Ordbank grouping + kaikki forms)
- [ ] 3.2 Full-text index over all kaikki example texts, searched with `_form_expansion`; dedup against own-list
- [ ] 3.3 Source repair: swapped fields, inline ` — ` split, citation drop, English heuristic (design K3/K4)
- [ ] 3.4 Ranking tiers 1–7 with and without hint (design K2)
- [ ] 3.5 Output `{example, translation?, pos?, sense?, type: example|quotation}`

## 3b. /examples — ordbokene

- [ ] 3b.1 Article PoS mapping (design O1)
- [ ] 3b.2 Sense: join all explanations, resolve `article_ref`/`entity` placeholders, collapse whitespace, drop unresolvable (O2)
- [ ] 3b.3 PoS-switch notes (`brukt som …:`) assign `pos` to their examples instead of sense (O3)
- [ ] 3b.4 Exact inflected form from `quote.items` for form matching (O4)
- [ ] 3b.5 Sub-articles at any depth → one `expression` candidate with `expression_examples` (O5)
- [ ] 3b.6 Ordering: expressions first, then tiers 1/2/5/6 (O6)

## 3c. /examples — lexin

- [ ] 3c.1 Entry filter: headword (normalised) equals query or query in `mor` forms; drop phrasal verbs/compounds (design L1)
- [ ] 3c.2 `kat` → canonical `pos` (L2)
- [ ] 3c.3 `eks` → `example` candidates with `def` as sense (L3)
- [ ] 3c.4 `idi` → `expression` candidates, final balanced parenthesis as sense (L4)
- [ ] 3c.5 Ordering as ordbokene (L5)

## 3d. /examples — tatoeba

- [ ] 3d.1 Import nob→eng links, the linked English sentences and the `idiom`/`proverb` tags alongside `nob_sentences` (design T1/T2)
- [ ] 3d.2 `translation` = all linked English joined ` / `; `type` expression/sentence (T1/T2)
- [ ] 3d.3 Order: expressions, then exact-form before other-form, then corpus ranking (T5)

## 3e. /examples — leipzig

- [ ] 3e.1 Rejection rules for captions, bylines, share text, date stamps, boilerplate (design Z2)
- [ ] 3e.2 Exact-form-first ordering for both corpus providers (Z1)
- [ ] 3e.3 Import `co_n` from the three archives; collocation filter + top-5 `expression` candidates with `expression_examples` (Z3); record cut-offs as tier-2
- [ ] 3e.4 Order expressions, then sentences (Z4)

## 4. Verification

- [ ] 4.1 Unit tests for repair rules, tiers and hint invariance
- [ ] 4.2 Verify acceptance.md C01–C04, E01–E03, K01–K10, O01–O09, L01–L07, T01–T06, Z01–Z06, I01 against the rebuilt dev stack
