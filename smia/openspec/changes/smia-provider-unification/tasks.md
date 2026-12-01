# Tasks

> Extended as each type/provider is locked in during design.

## 1. Cross-type candidate contract

- [ ] 1.1 Canonical PoS mapping helper (source tags → six Norwegian values, else absent) shared by all kinds
- [ ] 1.2 Optional `pos` request field: validated against the six values, part of cache identity, rejected otherwise
- [ ] 1.3 `best: true` marking at the response boundary per kind's rule
- [ ] 1.4 Amend `smia/CLAUDE.md`'s "Part of speech is an ordering signal" section: ordering moves into smia, never-a-filter stays

## 2. /examples shape

- [ ] 2.1 Rename candidate `text` → `example` at the response boundary for all five providers; normaliser + dedup on `example`
- [ ] 2.2 Pass-through of display-only `translation`/`pos`/`sense`/`type` where a provider has them

## 3. /examples — kaikki

- [ ] 3.1 Own-list lookup via lemma resolution (Ordbank grouping + kaikki forms)
- [ ] 3.2 Full-text index over all kaikki example texts, searched with `_form_expansion`; dedup against own-list
- [ ] 3.3 Source repair: swapped fields, inline ` — ` split, citation drop, English heuristic (design K3/K4)
- [ ] 3.4 Ranking tiers 1–7 with and without hint (design K2); `best` = first
- [ ] 3.5 Output `{example, translation?, pos?, sense?, type}`

## 4. Verification

- [ ] 4.1 Unit tests for repair rules, tiers and hint invariance
- [ ] 4.2 Verify acceptance.md C01–C04, E01, K01–K11 against the rebuilt dev stack
